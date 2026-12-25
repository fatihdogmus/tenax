# The image's entry point runs this once, when it creates the database cluster.
#
# The wire scripts need logins that PostgreSQL judges. scram_user has the password "correct horse",
# stored as a fixed verifier so that salt and keys are the same in every copy of the oracle.
# scram_nobody does not exist. Both must prove a password; everybody else stays trusted.
psql --username=postgres --dbname=postgres --set=ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE scram_user LOGIN
    PASSWORD 'SCRAM-SHA-256$4096:dGVuYXgtc2NyYW0tc2FsdA==$cc+s5iDgqMyACPsuVcqLbVz4sDrW2ZCDVg68aouGwRI=:L2LCys0u+VDdDnDPaAfrKlbMc7GW0XJQ8XnioJ6po0k=';
SQL

# The first line of pg_hba.conf that matches a connection decides, so these go before the trust lines.
sed --in-place \
    --expression='1i local all scram_user,scram_nobody scram-sha-256' \
    --expression='1i host all scram_user,scram_nobody all scram-sha-256' \
    "$PGDATA/pg_hba.conf"
