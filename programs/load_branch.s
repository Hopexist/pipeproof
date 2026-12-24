# A load followed at once by a branch on the loaded value. Each register is 0 before its load,
# and a branch that used that old 0 would go the wrong way.
# expect: a0=15 a1=0
    li   s0, 0x10000
    li   t0, 5
    sw   t0, 0(s0)
    li   a0, 0
    li   a1, 0
    lw   t1, 0(s0)
    beq  t1, t0, l1         # loaded value in rs1, taken
    li   a1, 1
l1: ori  a0, a0, 1
    lw   t2, 0(s0)
    bne  t0, t2, bad        # in rs2, not taken
    ori  a0, a0, 2
    lw   t3, 0(s0)
    blt  zero, t3, l2       # in rs2, taken
    li   a1, 2
l2: ori  a0, a0, 4
    lw   t4, 0(s0)
    bltu t4, t0, bad        # in rs1, not taken
    ori  a0, a0, 8
    ecall
bad:
    li   a1, 3
    ecall
