psql --username=postgres --dbname=postgres --set=ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE scram_user LOGIN
    PASSWORD 'SCRAM-SHA-256$4096:dGVuYXgtc2NyYW0tc2FsdA==$cc+s5iDgqMyACPsuVcqLbVz4sDrW2ZCDVg68aouGwRI=:L2LCys0u+VDdDnDPaAfrKlbMc7GW0XJQ8XnioJ6po0k=';
SQL

sed --in-place \
    --expression='1i local all scram_user,scram_nobody scram-sha-256' \
    --expression='1i host all scram_user,scram_nobody all scram-sha-256' \
    "$PGDATA/pg_hba.conf"
