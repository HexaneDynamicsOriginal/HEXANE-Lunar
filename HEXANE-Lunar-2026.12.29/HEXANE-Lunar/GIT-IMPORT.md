# Optional GitHub import

From this extracted folder, run these commands with Git and GitHub CLI authenticated on your own account. The bundle holds the same source, installer and version tag in a single Git commit. The first command works offline.

```bash
git clone HEXANE-Lunar.bundle ../lunar-repo
cd ../lunar-repo
git remote remove origin
gh repo create HEXANE-Lunar --private --source=. --remote=origin --push
git push origin v2026.12.29
```

Keep your private machine export outside the repository.
