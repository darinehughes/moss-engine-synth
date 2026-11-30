"""UI-independent transport with one worker, bounded queue, and stale-result rejection."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue, Empty
import threading
from .engine import render, RenderCancelled


class RenderController:
    def __init__(self, renderer=render):
        self.renderer = renderer
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='mes-render')
        self.results = Queue()
        self.generation = 0
        self.future = None
        self.cancel = None
        self.closed = False

    def stop(self):
        self.generation += 1
        if self.cancel:
            self.cancel.set()
        if self.future:
            self.future.cancel()

    def submit(self, preset, events, action):
        if self.closed:
            raise RuntimeError('Workshop is closed.')
        self.stop()
        token = self.generation
        cancel = self.cancel = threading.Event()
        # Remove queued results immediately; only the latest render may reach the UI.
        self.drain()
        self.future = self.executor.submit(self.renderer, preset, events, cancel)
        def complete(future):
            if future.cancelled() or cancel.is_set():
                return
            try:
                result, error = future.result(), None
            except RenderCancelled:
                return
            except Exception as exc:
                result, error = None, exc
            self.results.put((token, action, result, error))
        self.future.add_done_callback(complete)

    def drain(self):
        items = []
        while True:
            try:
                item = self.results.get_nowait()
            except Empty:
                break
            if item[0] == self.generation and not self.closed:
                items.append(item[1:])
        return items

    def close(self):
        self.stop()
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
