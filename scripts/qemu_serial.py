"""Drive a QEMU serial console and preserve the raw transcript."""
import os
import re
import selectors
import subprocess
import sys
import time


class Console:
    def __init__(self, argv, log, timeout=180):
        self.log = log
        self.timeout = timeout
        self.transcript = bytearray()
        self.cursor = 0
        self.start = time.monotonic()
        self.process = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        self.output = log.open("wb")
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def read(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not self.selector.select(remaining):
            raise TimeoutError(f"Serial deadline expired. See {self.log}")
        data = os.read(self.process.stdout.fileno(), 65536)
        self.output.write(data)
        self.output.flush()
        if os.environ.get("EDGEOS_LIVE_SERIAL") == "1":
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        self.transcript.extend(data)
        return data

    def expect(self, pattern, seconds=None):
        pattern = re.compile(pattern, re.MULTILINE)
        deadline = time.monotonic() + (self.timeout if seconds is None else seconds)
        start = self.cursor
        while True:
            match = pattern.search(self.transcript, start)
            if match:
                self.cursor = match.end()
                return bytes(self.transcript[start:match.start()]), tuple(
                    bytes(group) for group in match.groups()
                )
            if not self.read(deadline):
                raise RuntimeError(f"QEMU exited while waiting for {pattern.pattern!r}. See {self.log}")

    def send(self, line):
        self.process.stdin.write(line.encode() + b"\r")
        self.process.stdin.flush()

    def run(self, script, seconds=None):
        self.send(f"printf '\\n'; {{ {script}; }}; edgeos_rc=$?; printf '\\nEDGEOS_COMMAND_%s:%s\\n' END \"$edgeos_rc\"")
        output, (status,) = self.expect(rb"^EDGEOS_COMMAND_END:(\d+)\r?$", seconds)
        decoded = output.decode("utf-8", errors="replace")
        if int(status):
            raise RuntimeError(f"Guest command exited {int(status)}: {script}\n{decoded[-2500:]}")
        return decoded

    def shutdown(self, script):
        self.send(script)
        deadline = time.monotonic() + 45
        while self.read(deadline):
            pass
        if self.process.wait(timeout=5):
            raise RuntimeError(f"QEMU exited with error during shutdown. See {self.log}")
        if b"Power down" not in self.transcript and b"Powering off" not in self.transcript:
            raise RuntimeError(f"Guest poweroff was absent from the console. See {self.log}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.selector.close()
        self.process.stdout.close()
        self.process.stdin.close()
        self.output.close()
