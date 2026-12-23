#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>

namespace mes {
// One audio reader/writer; serialized non-audio state calls. All payload cells
// are atomic: unlike a plain-data seqlock, concurrent copying has no data race.
// The audio thread makes ONE bounded attempt and never waits for the UI.
template<unsigned N>
class StateMailbox {
public:
    using Values = std::array<double, N>;
    explicit StateMailbox(const Values& initial) {
        for (unsigned i=0;i<N;++i) { requested_[i]=initial[i]; rendered_[i]=initial[i]; }
    }
    void request(const Values& values) {
        std::lock_guard<std::mutex> guard(control_);
        request_version_.fetch_add(1);
        for (unsigned i=0;i<N;++i) requested_[i].store(values[i]);
        request_version_.fetch_add(1);
    }
    bool consume(Values& values, std::uint64_t& version) noexcept {
        const auto before=request_version_.load();
        if ((before&1) || before==version) return false;
        Values copy{};
        for(unsigned i=0;i<N;++i) copy[i]=requested_[i].load();
        if(before!=request_version_.load()) return false;
        values=copy; version=before; return true;
    }
    void publish(const Values& values, std::uint64_t applied) noexcept {
        render_version_.fetch_add(1);
        for(unsigned i=0;i<N;++i) rendered_[i].store(values[i]);
        applied_.store(applied);
        render_version_.fetch_add(1);
    }
    Values snapshot() {
        std::lock_guard<std::mutex> guard(control_);
        Values result{};
        std::uint64_t applied;
        for (;;) { // only the non-audio caller may retry
            const auto before=render_version_.load();
            if(before&1) continue;
            for(unsigned i=0;i<N;++i) result[i]=rendered_[i].load();
            applied=applied_.load();
            if(before==render_version_.load()) break;
        }
        if(applied!=request_version_.load())
            for(unsigned i=0;i<N;++i) result[i]=requested_[i].load();
        return result;
    }
private:
    static_assert(std::atomic<double>::is_always_lock_free);
    static_assert(std::atomic<std::uint64_t>::is_always_lock_free);
    std::array<std::atomic<double>,N> requested_{}, rendered_{};
    std::atomic<std::uint64_t> request_version_{0},render_version_{0},applied_{0};
    std::mutex control_; // never accessed by consume/publish
};
using StateExchange = StateMailbox<6>;
}
