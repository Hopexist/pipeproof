# The link register must stay unwritten when the jump traps.
# expect: a0=1 ra=0 cause=jalr
    li   a0, 1
    jalr ra, 2(zero)
    li   a0, 2
