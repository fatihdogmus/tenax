select 'before' as probe;
\! kill -KILL $PPID
select 'after' as probe;
