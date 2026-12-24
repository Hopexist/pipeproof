# Stalls and taken branches close together.
# expect: a0=5 a1=0 a2=6 a3=5 t1=5 t2=1
    li   s0, 0x10000
    li   t0, 5
    sw   t0, 0(s0)
    li   a1, 0
    li   t2, 1
    lw   t1, 0(s0)
    beq  t1, t0, l1         # waits for t1, which holds the next instruction in fetch
    li   a1, 1              # ... and that held instruction must still be flushed
    li   t1, 0
l1: mv   a0, t1
    beq  t0, t0, l2
    lw   t2, 0(s0)          # flushed load ...
    addi a1, t2, 1          # ... and its user, which would have stalled
l2: addi a2, t2, 5          # reads the register the flushed load names: no stall, old value
    j    l3
    lw   a1, 0(s0)
    sw   a1, 4(s0)
l3: lw   a3, 0(s0)
    ecall
