// Forgets all coverage collected before the first reset ends, so start-up values never count.
/* verilator coverage_off */
module coverage_start (
    input logic rst_n
);
  logic started;  // starts at 0 in every run that collects coverage
  /* verilator lint_off SYNCASYNCNET */
  always @(posedge rst_n) begin
    if (!started) $c("Verilated::threadContextp()->coveragep()->zero();");
    started <= 1'b1;
  end
endmodule

bind `TOP coverage_start coverage_start_i (.rst_n);
