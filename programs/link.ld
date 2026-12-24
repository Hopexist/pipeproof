/* Instruction memory starts at 0 and data memory at 0x10000. */
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS
{
  .text 0x0 : { *(.text .text.*) }
  .data 0x10000 : { *(.data .data.*) }
}
