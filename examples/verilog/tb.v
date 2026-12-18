`timescale 1ns/1ns
module tb;
    reg a, b, cin;
    wire sum, cout;
    integer i;

    full_adder dut (.a(a), .b(b), .cin(cin), .sum(sum), .cout(cout));

    initial begin
        $dumpfile("trace.vcd");
        $dumpvars(0, tb);
        for (i = 0; i < 8; i = i + 1) begin
            {a, b, cin} = i[2:0];
            #10;
            if (sum !== (a ^ b ^ cin) || cout !== ((a & b) | (a & cin) | (b & cin)))
                $fatal(1, "full adder mismatch for input %b", i[2:0]);
        end
        $finish;
    end
endmodule
