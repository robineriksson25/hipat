from __future__ import annotations
import base64
import os
import paramiko


def _sftp(path: str) -> str:
    """Normalize path to forward slashes for SFTP operations."""
    return path.replace('\\', '/')


def _win(path: str) -> str:
    """Normalize path to backslashes for PowerShell commands."""
    return path.replace('/', '\\')


class RemoteRunner:
    """Manages SSH/SFTP operations for remote tapih execution on a Windows server."""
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
        """Establish SSH and SFTP connections using system SSH agent keys."""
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
        path = _sftp(remote_path)
        parts = path.split('/')

        # Identify prefix: Windows drive (C:/) or POSIX absolute (/) or relative
        if parts and parts[0].endswith(':'):
            prefix = parts[0] + '/'
            rest = parts[1:]
        elif parts and parts[0] == '':
            prefix = '/'
            rest = parts[1:]
        else:
            prefix = ''
            rest = parts

        current = prefix
        for part in rest:
            if not part:
                continue
            current = (current + part) if (not current or current.endswith('/')) else (current + '/' + part)
            try:
                self.sftp.stat(current)
            except FileNotFoundError:
                try:
                    self.sftp.mkdir(current)
                except OSError:
                    pass

    def _upload_dir(self, local_dir: str, remote_dir: str):
        self._ensure_remote_dir(remote_dir)
        for item in os.listdir(local_dir):
            local_path = os.path.join(local_dir, item)
            remote_path = _sftp(remote_dir) + '/' + item
            if os.path.isfile(local_path):
                self.sftp.put(local_path, remote_path)
            elif os.path.isdir(local_path):
                self._upload_dir(local_path, remote_path)

    def upload_configs(self, local_tapih_path: str, batch_name: str):
        """Upload params.xml, Scenarios/, and TestCases/ to the remote batch directory."""
        remote_tapih = _sftp(self.remote_tapih_path)
        remote_batch = f"{remote_tapih}/batchs/{batch_name}"

        local_params = os.path.join(local_tapih_path, "params.xml")
        self.sftp.put(local_params, f"{remote_tapih}/params.xml")

        local_scenarios = os.path.join(local_tapih_path, "batchs", batch_name, "Scenarios")
        if os.path.isdir(local_scenarios):
            self._upload_dir(local_scenarios, f"{remote_batch}/Scenarios")

        local_testcases = os.path.join(local_tapih_path, "batchs", batch_name, "TestCases")
        if os.path.isdir(local_testcases):
            self._upload_dir(local_testcases, f"{remote_batch}/TestCases")

    def _ps(self, command: str) -> tuple:
        """Run a PowerShell command over SSH using base64 encoding to avoid shell quoting issues."""
        encoded = base64.b64encode(command.encode('utf-16-le')).decode('ascii')
        return self.client.exec_command(f'powershell -NoProfile -EncodedCommand {encoded}')

    def start_run(self, batch_name: str) -> int:
        """Launch tapih as a detached process on the remote server; return its PID."""
        remote_results = _win(self.remote_work_dir) + '\\results'
        self._ensure_remote_dir(_sftp(self.remote_work_dir) + '/results')
        log_path = _win(self.get_remote_log_path())
        tapih_win = _win(self.remote_tapih_path)

        # Inner command: set PYTHONPATH and run tapih, redirecting all output to log
        inner_cmd = (
            f'$env:PYTHONPATH = "{tapih_win}"; '
            f'tapih run "{remote_results}" "{tapih_win}" *>> "{log_path}"'
        )
        inner_encoded = base64.b64encode(inner_cmd.encode('utf-16-le')).decode('ascii')

        # Outer command: launch inner as a hidden detached process and return its PID
        outer_cmd = (
            f'$p = Start-Process powershell '
            f'-ArgumentList @("-NoProfile", "-EncodedCommand", "{inner_encoded}") '
            f'-WindowStyle Hidden -PassThru; '
            f'$p.Id'
        )
        _, stdout, _ = self._ps(outer_cmd)
        pid_str = stdout.read().decode().strip()
        return int(pid_str)

    def get_remote_log_path(self) -> str:
        return _sftp(self.remote_work_dir) + '/results/tapih_results.log'

    def is_running(self, pid: int) -> bool:
        cmd = (
            f'try {{ Get-Process -Id {pid} -ErrorAction Stop | Out-Null; '
            f'Write-Output alive }} catch {{ }}'
        )
        _, stdout, _ = self._ps(cmd)
        return stdout.read().decode().strip() == 'alive'

    def read_log_tail(self, n_lines: int = 200) -> str:
        log_path = _win(self.get_remote_log_path())
        cmd = f"Get-Content -Path '{log_path}' -Tail {n_lines} -ErrorAction SilentlyContinue"
        _, stdout, _ = self._ps(cmd)
        return stdout.read().decode(errors='replace')

    def find_remote_pdf(self) -> str | None:
        remote_results = _win(self.remote_work_dir) + '\\results'
        cmd = (
            f"Get-ChildItem -Path '{remote_results}' -Recurse -Filter 'ALIX_*.pdf' "
            f"-ErrorAction SilentlyContinue | "
            f"Select-Object -First 1 -ExpandProperty FullName"
        )
        _, stdout, _ = self._ps(cmd)
        path = stdout.read().decode().strip()
        return path if path else None

    def download_pdf(self, local_results_dir: str) -> str | None:
        """Download the generated PDF report from the remote server."""
        remote_pdf = self.find_remote_pdf()
        if not remote_pdf:
            return None
        os.makedirs(local_results_dir, exist_ok=True)
        local_pdf = os.path.join(local_results_dir, os.path.basename(remote_pdf))
        self.sftp.get(_sftp(remote_pdf), local_pdf)
        return local_pdf

    def kill_remote(self, pid: int):
        self._ps(f'Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue')

    def test_connection(self) -> bool:
        """Verify SSH connectivity by running a simple echo command."""
        try:
            self.connect()
            _, stdout, _ = self._ps('Write-Output ok')
            result = stdout.read().decode().strip() == 'ok'
            self.disconnect()
            return result
        except Exception:
            return False
