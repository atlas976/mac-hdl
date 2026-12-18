`timescale 1ns/1ns
module full_adder (
    input wire a, b, cin,
    output wire sum, cout
);
    assign {cout, sum} = {1'b0, a} + {1'b0, b} + {1'b0, cin};
endmodule
