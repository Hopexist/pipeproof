# Back-to-back writes to one register, then a read. The newer value must win.
# expect: a0=2 a1=2 a2=7 a3=7 a4=5 a5=5 a6=3 a7=3 s3=2 s5=7
    li   s0, 0x10000
    li   t0, 7
    sw   t0, 0(s0)
    li   a0, 1
    li   a0, 2
    mv   a1, a0             # both forwarding sources match
    li   a2, 1
    lw   a2, 0(s0)
    mv   a3, a2             # the newer write is a load
    lw   a4, 0(s0)
    li   a4, 5
    mv   a5, a4             # the older write is a load
    li   a6, 1
    li   a6, 2
    li   a6, 3
    mv   a7, a6
    li   s2, 1
    li   s2, 2
    add  s3, zero, s2       # the same, read through rs2
    li   s4, 1
    lw   s4, 0(s0)
    add  s5, zero, s4
    ecall
