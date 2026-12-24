module imm_gen
  import rv32_pkg::*;
(
    input  logic [31:7] insn,
    input  imm_type_e   imm_type,
    output logic [31:0] imm
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign imm = '0;
endmodule
