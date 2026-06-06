#!/bin/bash
# Example commands to push this repo to GitHub and create a Hugging Face Space.
# Replace <YOUR_GITHUB_URL> with your repository's remote URL (e.g. git@github.com:you/repo.git)

set -e

# Initialize git (if not already)
if [ ! -d .git ]; then
  git init
  git add .
  git commit -m "Initial commit - prepare for HF Space"
fi

# Add remote and push (replace placeholder)
# git remote add origin <YOUR_GITHUB_URL>
# git branch -M main
# git push -u origin main

cat <<'EOF'
Next steps (manual):
1. Create a GitHub repository and push your code (uncomment and set remote above).
2. On Hugging Face, create a new Space and select Streamlit or Gradio as runtime.
3. Connect your GitHub repo to the Space (or push directly to the Space repo).
4. In Space settings -> Secrets, add VT_API_KEY with your VirusTotal API key.
5. The Space will build using requirements.txt and deploy.
EOF
