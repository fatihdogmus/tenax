select 'before' as probe;
select * from (values (1, 'one'), (2, 'two')) as t (id, name) order by id;
select 'after' as probe;
