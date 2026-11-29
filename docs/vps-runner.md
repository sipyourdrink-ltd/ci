# Self-hosted runner for private repositories

One runner on the VPS, registered at organization level, in a runner group that is restricted to private repositories.

## One-time setup (organization owner)

1. **Runner group.** Organization → Settings → Actions → Runner groups → *New runner group* `private-vps`. Repository access: *Selected repositories* (the private ones only). Leave *Allow public repositories* **off**.
2. **Runner.** In that group: *New self-hosted runner* → Linux x64. Run the shown `config.sh` on the VPS as an unprivileged user `gh-runner` (no sudo, no docker group unless a job needs it) with:

   ```sh
   ./config.sh --url https://github.com/sipyourdrink-ltd --token <one-time token from the page> \
     --runnergroup private-vps --labels vps --name vps-1 --unattended
   sudo ./svc.sh install gh-runner && sudo ./svc.sh start
   ```

   The registration token is single-use and expires in one hour; it is pasted on the VPS only and never committed.
3. **Callers.** Private repositories pass `runs-on: '["self-hosted","linux","vps"]'` to `node-ci.yml`.

## Operating rules

- `--ephemeral` is preferred when the runner is wrapped by a restart loop (one job per registration, clean work directory).
- The runner user owns no deploy keys, cloud tokens or SSH keys to other hosts. Deploy credentials, when a workflow needs them, come from repository secrets.
- Check that the service is active after host reboots and package updates: `systemctl status 'actions.runner.*'`.
