# expect: a0=0x8899aabb a1=0xffffffbb a2=0xbb a3=0xffff8899 a4=0x8899 a5=0x7799aabb a6=0x12347799 a7=0x12347799
    li   s0, 0x10000
    li   t0, 0x8899aabb
    sw   t0, 0(s0)
    lw   a0, 0(s0)
    lb   a1, 0(s0)
    lbu  a2, 0(s0)
    lh   a3, 2(s0)
    lhu  a4, 2(s0)
    li   t1, 0x77
    sb   t1, 3(s0)
    lw   a5, 0(s0)
    li   t2, 0x1234
    addi s1, s0, 8
    sh   t2, -2(s1)
    lhu  t3, 2(s0)
    sh   t3, -4(s1)
    lw   a6, 4(s0)
    mv   a7, a6
    ecall
