check(subject(0), false);
check(subject(-0), false);
check(subject(1), true);
check(subject(-2), false);
check(subject(Infinity), true);
check(subject(NaN), false);
check(subject('1'), false);
check(subject(null), false);
