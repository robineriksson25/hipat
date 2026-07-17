from __future__ import annotations
import paramiko
import os
import stat
from pathlib import PurePosixPath


class RemoteRunner:
    def __init__(self, host: str, port: int, username: str,
                 remote_tapih_path: str, remote_work_dir: str):
        self.host = host
        self.port = port
        self.username = username
        self.remote_tapih_path = remote_tapih_path
        self.remote_work_dir = remote_work_dir
        self.client: paramiko.SSHClient | None = None
        self.sftp: paramiko.SFTPClient | None = None

    def connect(self):
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.client.connect(
            hostname=self.host,
            port=self.port,
            username=self.username,
        )
        self.sftp = self.client.open_sftp()

    def disconnect(self):
        if self.sftp:
            self.sftp.close()
            self.sftp = None
        if self.client:
            self.client.close()
            self.client = None

    def _ensure_remote_dir(self, remote_path: str):
        parts = PurePosixPath(remote_path).parts
        current = ""
        for part in parts:
            current = current + "/" + part if current else part
            if not current.startswith("/"):
                current = "/" + current
            try:
                self.sftp.stat(current)
            except FileNotFoundError:
                self.sftp.mkdir(current)

    def _upload_dir(self, local_dir: str, remote_dir: str):
        self._ensure_remote_dir(remote_dir)
        for item in os.listdir(local_dir):
            local_path = os.path.join(local_dir, item)
            remote_path = f"{remote_dir}/{item}"
            if os.path.isfile(local_path):
                self.sftp.put(local_path, remote_path)
            elif os.path.isdir(local_path):
                self._upload_dir(local_path, remote_path)

    def upload_configs(self, local_tapih_path: str, batch_name: str):
        remote_batch = f"{self.remote_tapih_path}/batchs/{batch_name}"

        local_params = os.path.join(local_tapih_path, "params.xml")
        self.sftp.put(local_params, f"{self.remote_tapih_path}/params.xml")

        local_scenarios = os.path.join(local_tapih_path, "batchs", batch_name, "Scenarios")
        if os.path.isdir(local_scenarios):
            self._upload_dir(local_scenarios, f"{remote_batch}/Scenarios")

        local_testcases = os.path.join(local_tapih_path, "batchs", batch_name, "TestCases")
        if os.path.isdir(local_testcases):
            self._upload_dir(local_testcases, f"{remote_batch}/TestCases")

    def start_run(self, batch_name: str) -> int:
        remote_results = f"{self.remote_work_dir}/results"
        self._ensure_remote_dir(remote_results)
        log_path = self.get_remote_log_path()

        cmd = (
            f"cd {self.remote_work_dir} && "
            f"PYTHONPATH={self.remote_tapih_path} "
            f"nohup tapih run {remote_results} {self.remote_tapih_path} "
            f"> {log_path} 2>&1 & echo $!"
        )
        _, stdout, _ = self.client.exec_command(cmd)
        pid_str = stdout.read().decode().strip()
        return int(pid_str)

    def get_remote_log_path(self) -> str:
        return f"{self.remote_work_dir}/results/tapih_results.log"

    def is_running(self, pid: int) -> bool:
        _, stdout, _ = self.client.exec_command(f"kill -0 {pid} 2>/dev/null && echo alive")
        return stdout.read().decode().strip() == "alive"

    def read_log_tail(self, n_lines: int = 200) -> str:
        log_path = self.get_remote_log_path()
        _, stdout, _ = self.client.exec_command(f"tail -n {n_lines} {log_path} 2>/dev/null")
        return stdout.read().decode(errors="replace")

    def find_remote_pdf(self) -> str | None:
        remote_results = f"{self.remote_work_dir}/results"
        cmd = f"find {remote_results} -path '*/report/ALIX_*.pdf' -type f 2>/dev/null | head -1"
        _, stdout, _ = self.client.exec_command(cmd)
        path = stdout.read().decode().strip()
        return path if path else None

    def download_pdf(self, local_results_dir: str) -> str | None:
        remote_pdf = self.find_remote_pdf()
        if not remote_pdf:
            return None
        os.makedirs(local_results_dir, exist_ok=True)
        local_pdf = os.path.join(local_results_dir, os.path.basename(remote_pdf))
        self.sftp.get(remote_pdf, local_pdf)
        return local_pdf

    def kill_remote(self, pid: int):
        self.client.exec_command(f"kill {pid} 2>/dev/null")

    def test_connection(self) -> bool:
        try:
            self.connect()
            _, stdout, _ = self.client.exec_command("echo ok")
            result = stdout.read().decode().strip() == "ok"
            self.disconnect()
            return result
        except Exception:
            return False
