from .agent import Run


class Service:
    def __init__(self, repo):
        self.repo = repo
        self.runs = {}
        self.accumulators = {}
        self.checkpoint_elapsed = 0
        for state in repo.restore_active():
            run = Run(repo, saved=state)
            run.world.paused = True
            run.version += 1
            run.log("恢复", "后端已恢复检查点；为避免自动执行，保持暂停")
            run.persist()
            self.runs[run.id] = run
        repo.commit()

    def get(self, run_id):
        if run_id not in self.runs:
            saved = self.repo.load(run_id)
            if not saved:
                raise KeyError("演示不存在")
            self.runs[run_id] = Run(self.repo, saved=saved)
        return self.runs[run_id]

    def create(self, options):
        run = Run(self.repo, options=options)
        self.runs[run.id] = run
        run.persist()
        self.repo.commit()
        return run

    def command(self, run_id, request_id, name, value=None):
        operation = f"{name}:{value}"
        receipt = self.repo.receipt(run_id, request_id)
        if receipt:
            if receipt["operation"] != operation:
                raise ValueError("同一request_id不能用于不同操作")
            return self.get(receipt["result_run"])
        run = self.get(run_id)
        run.command(name, value)
        if name in ('pause', 'end_demo'):
            self.accumulators[run_id] = 0
        self.repo.remember(run_id, request_id, operation, run_id)
        run.persist()
        self.repo.commit()
        return run

    def reset(self, run_id, request_id, options, *, resolve=None):
        import json
        operation = "reset:" + json.dumps(options, sort_keys=True)
        receipt = self.repo.receipt(run_id, request_id)
        if receipt:
            if receipt["operation"] != operation:
                raise ValueError("同一request_id不能用于不同操作")
            return self.get(receipt["result_run"])
        old = self.get(run_id)
        if old.retired:
            raise ValueError("旧演示已经结束")
        if resolve is not None:
            options = resolve()
        old.world.paused = True
        old.retired = True
        old.llm_generation += 1
        old.resident_generation += 1
        old.version += 1
        old.log("演示重置", "旧记录保留，已切换至新演示")
        old.persist()
        new = Run(self.repo, options=options)
        self.runs[new.id] = new
        self.repo.remember(run_id, request_id, operation, new.id)
        new.persist()
        self.repo.commit()
        return new

    def step(self, real_seconds):
        self.checkpoint_elapsed += real_seconds
        for run in list(self.runs.values()):
            if run.retired or run.world.paused or not run.world.started:
                continue
            accumulator = self.accumulators.get(run.id, 0) + real_seconds * run.world.speed
            seq = run.seq
            while accumulator >= .05:
                run.advance(.05)
                accumulator -= .05
                if run.world.paused:
                    accumulator = 0
                    break
            self.accumulators[run.id] = accumulator
            if run.seq != seq or self.checkpoint_elapsed >= 1:
                run.persist()
        self.repo.commit()
        if self.checkpoint_elapsed >= 1:
            self.checkpoint_elapsed = 0

    def close(self):
        for run in self.runs.values():
            run.persist()
        self.repo.commit()
        self.repo.close()
