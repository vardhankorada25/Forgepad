check(subject("2h"),7200000);
check(subject("45m"),2700000);
check(subject("-3s"),-3000);
check(subject("1.5 days"),129600000);
check(subject("1w"),604800000);
check(subject("bad"),undefined);
check(subject(4500),"5s");
check(subject(3600000,{long:true}),"1 hour");
check(subject(-120000,{long:true}),"-2 minutes");
