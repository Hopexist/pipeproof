# expect: a0=0xfffffffe a1=8 a2=2 a3=11 a4=9 a5=1 a6=0 a7=0xfffffff8 s2=7 s3=0xfffffff5 s4=1 s5=0
    li   t0, 5
    li   t1, 3
    sub  a0, t1, t0
    add  a1, t0, t1
    sub  a2, t0, t1
    ori  a3, t1, 8
    addi a4, t0, 4
    and  a5, t0, t1
    andi a6, t0, 2
    addi a7, zero, -8
    or   s2, t0, t1
    xori s3, t0, -16
    slt  s4, a7, t0
    sltu s5, a7, t0
    ecall
