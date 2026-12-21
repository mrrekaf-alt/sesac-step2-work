"""Streamlit 세션이 열려 있는 동안 같은 이벤트 루프와 MCP 연결을 사용합니다."""

import asyncio
from concurrent.futures import Future
from threading import Thread

from assistant_graph import open_graph, turn


class ChatSession:
    def __init__(self, model):
        self.ready = Future()
        self.thread = Thread(target=self._run, args=(model,), daemon=True)
        self.thread.start()

    def _run(self, model):
        try:
            asyncio.run(self._serve(model))
        except Exception as exc:
            if not self.ready.done():
                self.ready.set_exception(exc)

    async def _serve(self, model):
        async with open_graph(model=model) as (graph, _, _):
            self.loop = asyncio.get_running_loop()
            self.stop = asyncio.Event()
            self.ready.set_result(graph)
            await self.stop.wait()

    def ask(self, thread_id, question=None, decisions=None):
        graph = self.ready.result(timeout=120)
        task = turn(graph, thread_id, question, decisions)
        return asyncio.run_coroutine_threadsafe(task, self.loop).result()

    def close(self):
        if hasattr(self, "loop") and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.stop.set)
