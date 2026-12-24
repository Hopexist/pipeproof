module alu
  import rv32_pkg::*;
(
    input  alu_op_e     op,
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] result
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign result = '0;
endmodule
