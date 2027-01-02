function ask_isolation()
   local drv = sysbench.sql.driver()
   local con = drv:connect()
   local row = con:query_row("SHOW transaction_isolation")
   print(row)
   con:disconnect()
end

sysbench.cmdline.commands = {
   isolation = { ask_isolation },
}
