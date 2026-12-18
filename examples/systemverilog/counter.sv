module counter (
    input logic clk, reset,
    output logic [3:0] count
);
    always_ff @(posedge clk)
        count <= reset ? 4'd0 : count + 4'd1;
endmodule
