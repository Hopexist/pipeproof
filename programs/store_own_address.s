# Stores whose data and address are the same register, one to three instructions after it is written.
# expect: a0=0x10000 a1=0x10004 a2=0x10008 a3=0x20000 a4=0x20004 a5=0x20008 t0=0x10000 t1=0x20000
    lui  t0, 0x10
    sw   t0, 0(t0)          # upper, distance 1
    lui  t0, 0x10
    nop
    sw   t0, 4(t0)          # upper, distance 2
    lui  t0, 0x10
    nop
    nop
    sw   t0, 8(t0)          # upper, distance 3
    lw   a0, 0(t0)
    lw   a1, 4(t0)
    lw   a2, 8(t0)
    addi a1, a1, 4
    addi a2, a2, 8
    lui  t2, 0x20
    addi t1, t2, 0
    sw   t1, 0(t1)          # alu, distance 1
    addi t1, t2, 0
    nop
    sw   t1, 4(t1)          # alu, distance 2
    sw   t2, 12(t0)
    lw   t1, 12(t0)
    sw   t1, 8(t1)          # load, distance 1
    lw   a3, 0(t2)
    lw   a4, 4(t2)
    lw   a5, 8(t2)
    addi a4, a4, 4
    addi a5, a5, 8
    ecall
