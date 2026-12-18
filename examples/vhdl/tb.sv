module tb;
    logic clk = 0;
    logic reset = 1;
    wire [3:0] count;
    counter dut (.clk(clk), .reset(reset), .count(count));

    always #5 clk = ~clk;
    initial begin
        $dumpfile("trace.vcd");
        $dumpvars(0, tb);
        for (int i = 0; i <= 20; i++) begin
            @(negedge clk);
            if (count !== i[3:0]) $fatal(1, "counter mismatch");
            reset = 0;
        end
        $finish;
    end
endmodule
