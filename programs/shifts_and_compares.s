# expect: a0=0x80000000 a1=1 a2=0xffffffff a3=0x80000000 a4=0x40000000 a5=0xf8000000 a6=1 a7=0 s2=1 s3=0x7fffffff
    li   t0, 1
    li   t1, 31
    li   t2, 0x80000000
    sll  a0, t0, t1
    srl  a1, t2, t1
    sra  a2, t2, t1
    slli a3, t0, 31
    srli a4, t2, 1
    srai a5, t2, 4
    slti a6, t2, 0
    sltiu a7, t2, 1
    sltiu s2, t0, -1        # the immediate is sign-extended, then compared as unsigned
    xor  s3, t2, a2
    ecall
