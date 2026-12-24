# A misaligned JALR traps without writing its link register.
# The write to a0 and the store just before it must finish; nothing after it may happen.
# expect: a0=1 a1=0 ra=0 cause=jalr 0x10000=7 0x10004=0
    li   s0, 0x10000
    li   t0, 7
    li   t1, 0x10002
    li   a0, 1
    sw   t0, 0(s0)
    jalr ra, 2(zero)
    sw   t0, 4(s0)
    li   a0, 2
    lw   a1, 0(s0)
