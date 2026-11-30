#include "mes/state_exchange.hpp"
#include <atomic>
#include <iostream>
#include <thread>

int main() {
    using Values=mes::StateExchange::Values;
    mes::StateExchange state{{0,0,0,0,0,0}};
    std::atomic<bool> stop{false}, failed{false};
    std::thread audio([&] {
        Values values{};
        std::uint64_t version=0;
        while(!stop.load()) {
            if(state.consume(values,version))
                for(double value:values) if(value!=values[0]) failed=true;
            state.publish(values,version);
        }
    });
    for(unsigned i=1;i<=20000;++i) {
        Values values{}; values.fill(double(i)); state.request(values);
        // Saving immediately must see the new request, even before an audio block.
        if(state.snapshot()!=values) failed=true;
    }
    stop=true; audio.join();
    Values final{};final.fill(20001);state.request(final);
    Values consumed{};std::uint64_t version=0;
    if(!state.consume(consumed,version)||consumed!=final) failed=true;
    state.publish(consumed,version);
    if(state.snapshot()!=final || state.consume(consumed,version)) failed=true;
    if(failed) {std::cerr<<"state exchange failed\n";return 1;}
    std::cout<<"20000 concurrent state restores, coherent snapshots and pending recall passed\n";
}
