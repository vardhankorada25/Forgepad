check(subject.arrayLast([]),undefined);
check(subject.arrayLast([1]),1);
check(subject.arrayLast([1,2]),2);
check(subject.arrayLast([true,null]),null);
check(subject.arrayLast(["a","b",""]), "");
