// Phase 0 toolchain check only. Phase 1 replaces it with the real ALU.
module toy_alu (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        op,
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] result
);
  always_ff @(posedge clk) begin
    if (!rst_n) result <= '0;
    else        result <= op ? a - b : a + b;
  end

  a_reset_clears: assert property (@(posedge clk) !rst_n |=> result == '0);
endmodule
