import asyncio
from datetime import timedelta

from google.protobuf.duration_pb2 import Duration
from temporalio import activity, workflow
from temporalio.api.enums.v1 import EventType
from temporalio.api.replication.v1 import ClusterReplicationConfig
from temporalio.api.workflowservice.v1 import RegisterNamespaceRequest
from temporalio.client import Client, WorkflowFailureError
from temporalio.common import RetryPolicy
from temporalio.converter import DataConverter, DefaultFailureConverter
from temporalio.exceptions import ApplicationError, ApplicationErrorCategory, CancelledError
from temporalio.service import RPCError, RPCStatusCode
from temporalio.worker import Worker

NAMESPACE = "record"
TASK_QUEUE = "record"
WORKER_IDENTITY = "record-worker"
CLUSTER_NAME = "active"
WORKFLOW_TIMER_ID = "record-timer-retry"
WORKFLOW_SIGNALS_ID = "record-signals-query"
WORKFLOW_CANCEL_ID = "record-cancel"
WORKFLOW_FAILURE_ID = "record-failure"
WORKFLOW_RESTART_ID = "record-restart"
FIRST_SIGNAL_VALUE = "first-signal"
SECOND_SIGNAL_VALUE = "second-signal"
RESTART_SIGNAL_VALUE = "after-restart"
ACTIVITY_RESULT = "activity-succeeded"
NON_RETRYABLE_MESSAGE = "record non-retryable failure"
HEALTH_TIMEOUT = timedelta(seconds=2)
NAMESPACE_READY_ATTEMPTS = 20
NAMESPACE_READY_INITIAL_DELAY = 0.1
NAMESPACE_READY_MAX_DELAY = 2.0


class RecordingFailureConverter(DefaultFailureConverter):
    def to_failure(self, exception, payload_converter, failure):
        super().to_failure(exception, payload_converter, failure)
        failure.stack_trace = ""


DATA_CONVERTER = DataConverter(failure_converter_class=RecordingFailureConverter)


@activity.defn
async def flaky_activity() -> str:
    if activity.info().attempt == 1:
        raise ApplicationError(
            "record first activity attempt",
            category=ApplicationErrorCategory.BENIGN,
        )
    return ACTIVITY_RESULT


@workflow.defn
class TimerRetryWorkflow:
    @workflow.run
    async def run(self) -> str:
        await workflow.sleep(timedelta(seconds=1))
        return await workflow.execute_activity(
            flaky_activity,
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(maximum_attempts=2),
        )


@workflow.defn
class SignalsWorkflow:
    def __init__(self):
        self._first = None
        self._second = None

    @workflow.run
    async def run(self) -> str:
        await workflow.wait_condition(lambda: self._first is not None)
        await workflow.wait_condition(lambda: self._second is not None)
        return f"{self._first}:{self._second}"

    @workflow.signal
    def first_signal(self, value: str) -> None:
        self._first = value

    @workflow.signal
    def second_signal(self, value: str) -> None:
        self._second = value

    @workflow.query
    def progress(self) -> str:
        if self._second is not None:
            return "both"
        if self._first is not None:
            return f"first:{self._first}"
        return "none"


@workflow.defn
class CancelWorkflow:
    def __init__(self):
        self._waiting = False
        self._finished = False

    @workflow.run
    async def run(self) -> str:
        self._waiting = True
        await workflow.wait_condition(lambda: self._finished)
        return "not-cancelled"

    @workflow.query
    def waiting(self) -> bool:
        return self._waiting


@workflow.defn
class FailingWorkflow:
    @workflow.run
    async def run(self) -> str:
        raise ApplicationError(NON_RETRYABLE_MESSAGE, non_retryable=True)


@workflow.defn
class RestartWorkflow:
    def __init__(self):
        self._waiting = False
        self._finished = False
        self._value = None

    @workflow.run
    async def run(self) -> str:
        self._waiting = True
        await workflow.wait_condition(lambda: self._finished)
        return self._value

    @workflow.signal
    def finish(self, value: str) -> None:
        self._value = value
        self._finished = True

    @workflow.query
    def waiting(self) -> bool:
        return self._waiting


async def _check_health(address):
    try:
        client = await Client.connect(
            address,
            namespace=NAMESPACE,
            identity=WORKER_IDENTITY,
            connect_timeout=HEALTH_TIMEOUT,
        )
        return await client.service_client.check_health(timeout=HEALTH_TIMEOUT)
    except Exception:
        return False


def check_health(address):
    try:
        return asyncio.run(_check_health(address))
    except Exception:
        return False


def _namespace_request():
    return RegisterNamespaceRequest(
        namespace=NAMESPACE,
        workflow_execution_retention_period=Duration(seconds=24 * 60 * 60),
        clusters=[ClusterReplicationConfig(cluster_name=CLUSTER_NAME)],
        active_cluster_name=CLUSTER_NAME,
    )


def _namespace_not_found(error):
    return (
        isinstance(error, RPCError)
        and error.status == RPCStatusCode.NOT_FOUND
        and error.message == f"Namespace {NAMESPACE} is not found."
    )


async def _start_when_ready(client, workflow_run, workflow_id):
    delay = NAMESPACE_READY_INITIAL_DELAY
    for attempt in range(NAMESPACE_READY_ATTEMPTS):
        try:
            return await client.start_workflow(
                workflow_run,
                id=workflow_id,
                task_queue=TASK_QUEUE,
            )
        except RPCError as error:
            if not _namespace_not_found(error) or attempt + 1 == NAMESPACE_READY_ATTEMPTS:
                raise
            await asyncio.sleep(delay)
            delay = min(delay * 2, NAMESPACE_READY_MAX_DELAY)
    raise RuntimeError("Temporal namespace did not become ready")


async def _run_before_restart(client, first_handle):
    result = await first_handle.result()
    if result != ACTIVITY_RESULT:
        raise RuntimeError(f"Temporal timer workflow returned {result!r}")
    signals_handle = await client.start_workflow(
        SignalsWorkflow.run,
        id=WORKFLOW_SIGNALS_ID,
        task_queue=TASK_QUEUE,
    )
    await signals_handle.signal("first_signal", FIRST_SIGNAL_VALUE)
    progress = await signals_handle.query("progress")
    expected_progress = f"first:{FIRST_SIGNAL_VALUE}"
    if progress != expected_progress:
        raise RuntimeError(f"Temporal signal workflow query returned {progress!r}")
    await signals_handle.signal("second_signal", SECOND_SIGNAL_VALUE)
    result = await signals_handle.result()
    expected_result = f"{FIRST_SIGNAL_VALUE}:{SECOND_SIGNAL_VALUE}"
    if result != expected_result:
        raise RuntimeError(f"Temporal signal workflow returned {result!r}")
    cancel_handle = await client.start_workflow(
        CancelWorkflow.run,
        id=WORKFLOW_CANCEL_ID,
        task_queue=TASK_QUEUE,
    )
    waiting = await cancel_handle.query("waiting")
    if waiting is not True:
        raise RuntimeError("Temporal cancel workflow was not waiting")
    await cancel_handle.cancel()
    try:
        await cancel_handle.result()
    except WorkflowFailureError as error:
        if not isinstance(error.cause, CancelledError):
            raise RuntimeError("Temporal cancel workflow did not report cancellation") from None
    else:
        raise RuntimeError("Temporal cancel workflow was not cancelled")
    failure_handle = await client.start_workflow(
        FailingWorkflow.run,
        id=WORKFLOW_FAILURE_ID,
        task_queue=TASK_QUEUE,
    )
    try:
        await failure_handle.result()
    except WorkflowFailureError as error:
        cause = error.cause
        if (
            not isinstance(cause, ApplicationError)
            or cause.message != NON_RETRYABLE_MESSAGE
            or not cause.non_retryable
        ):
            raise RuntimeError("Temporal failing workflow did not report its error") from None
    else:
        raise RuntimeError("Temporal failing workflow did not fail")
    restart_handle = await client.start_workflow(
        RestartWorkflow.run,
        id=WORKFLOW_RESTART_ID,
        task_queue=TASK_QUEUE,
    )
    waiting = await restart_handle.query("waiting")
    if waiting is not True:
        raise RuntimeError("Temporal restart workflow was not waiting")
    return restart_handle


async def _run_after_restart(first_handle, restart_handle):
    await restart_handle.signal("finish", RESTART_SIGNAL_VALUE)
    result = await restart_handle.result()
    if result != RESTART_SIGNAL_VALUE:
        raise RuntimeError(f"Temporal restart workflow returned {result!r}")
    history = await first_handle.fetch_history()
    if not history.events:
        raise RuntimeError("Temporal first workflow history is empty")
    last_event = history.events[-1]
    if (
        last_event.event_type != EventType.EVENT_TYPE_WORKFLOW_EXECUTION_COMPLETED
        or not last_event.HasField("workflow_execution_completed_event_attributes")
    ):
        raise RuntimeError("Temporal first workflow did not end with a completion event")


async def _run_workload(address, restart):
    client = await Client.connect(
        address,
        namespace=NAMESPACE,
        identity=WORKER_IDENTITY,
        data_converter=DATA_CONVERTER,
    )
    await client.workflow_service.register_namespace(_namespace_request())
    first_handle = await _start_when_ready(
        client, TimerRetryWorkflow.run, WORKFLOW_TIMER_ID
    )
    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[
            TimerRetryWorkflow,
            SignalsWorkflow,
            CancelWorkflow,
            FailingWorkflow,
            RestartWorkflow,
        ],
        activities=[flaky_activity],
        identity=WORKER_IDENTITY,
    ):
        restart_handle = await _run_before_restart(client, first_handle)
        await asyncio.to_thread(restart)
        await _run_after_restart(first_handle, restart_handle)


def run_workload(address, restart):
    asyncio.run(_run_workload(address, restart))
