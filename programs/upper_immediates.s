# expect: a0=0xfffff000 a1=0x1004 a2=0x12345678 a3=0xdeadbeef a4=0xffffffff a5=0x800
    lui   a0, 0xfffff
    auipc a1, 1
    li    a2, 0x12345678
    li    a3, 0xdeadbeef     # the low part is negative, so LUI rounds up
    li    a4, -1
    li    a5, 0x800
    fence
    ecall
