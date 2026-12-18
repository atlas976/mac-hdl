#include "VmacHdl.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>

int main(int argc, char** argv) {
    if (argc != 3) return 1;
    VerilatedContext context;
    context.threads(1);
    context.traceEverOn(true);
    context.commandArgs(argc, argv);
    VmacHdl model{&context, ""};

    // Convert femtoseconds to whole model ticks without changing HDL timescales.
    uint64_t limit = std::strtoull(argv[1], nullptr, 10);
    for (int exponent = -15; exponent < context.timeprecision(); ++exponent)
        limit /= 10;

    while (!context.gotFinish()) {
        model.eval();
        if (context.gotFinish() || !model.eventsPending()) break;
        const auto next = model.nextTimeSlot();
        if (next > limit) {
            std::printf("simulation stopped by --stop-time @%s\n", argv[2]);
            break;
        }
        context.time(next);
    }
    model.final();
    return 0;
}
