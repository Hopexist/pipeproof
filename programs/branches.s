# Each correct decision sets one bit; a wrong one skips it or lands on "bad".
# expect: a0=0x3f a1=0
    li   t0, -1
    li   t1, 1
    li   a0, 0
    li   a1, 0
    beq  t0, t1, bad
    bne  t0, t0, bad
    blt  t1, t0, bad
    bge  t0, t1, bad
    bltu t0, t1, bad
    bgeu t1, t0, bad
    beq  t0, t0, l1
    j    bad
l1: ori  a0, a0, 1
    bne  t0, t1, l2
    j    bad
l2: ori  a0, a0, 2
    blt  t0, t1, l3
    j    bad
l3: ori  a0, a0, 4
    bge  t1, t0, l4
    j    bad
l4: ori  a0, a0, 8
    bltu t1, t0, l5
    j    bad
l5: ori  a0, a0, 16
    bgeu t0, t1, l6
    j    bad
l6: ori  a0, a0, 32
    ecall
bad:
    li   a1, 1
    ecall
