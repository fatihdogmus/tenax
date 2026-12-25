import os
import socket
import sys
import threading
import time

PORT = 4999
STREAMS = 4
PERIOD = 1.0


def speak(connection, stream):
    time.sleep(stream * PERIOD / STREAMS)
    try:
        while True:
            connection.sendall(b"%d\n" % time.monotonic_ns())
            time.sleep(PERIOD)
    except OSError:
        pass


def listen(lines, speaker, listener, stream, directory):
    with open(f"{directory}/{listener}.{speaker}.{stream}", "a", buffering=1) as heard:
        try:
            for line in lines:
                heard.write(f"{speaker} {listener} {int(line)} {time.monotonic_ns()}\n")
        except OSError:
            pass


def talk(connection, lines, me, other, stream, directory):
    threading.Thread(target=speak, args=(connection, stream), daemon=True).start()
    listen(lines, other, me, stream, directory)


def answer(connection):
    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    lines = connection.makefile("rb")
    other, me, stream, directory = lines.readline().decode().split()
    talk(connection, lines, me, other, int(stream), directory)
    connection.close()


def serve():
    server = socket.create_server(("", PORT), backlog=256)
    while True:
        connection, _ = server.accept()
        threading.Thread(target=answer, args=(connection,), daemon=True).start()


def watch(me, directory, seconds, peers):
    os.makedirs(directory, exist_ok=True)
    for peer in peers:
        for stream in range(STREAMS):
            connection = socket.create_connection((f"{peer}-net", PORT), timeout=5)
            connection.settimeout(None)
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            connection.sendall(f"{me} {peer} {stream} {directory}\n".encode())
            lines = connection.makefile("rb")
            threading.Thread(target=talk, args=(connection, lines, me, peer, stream, directory), daemon=True).start()
    time.sleep(seconds)


if len(sys.argv) == 1:
    serve()
else:
    watch(sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4:])
