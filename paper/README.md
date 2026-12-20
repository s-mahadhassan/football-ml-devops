# Journal manuscript (IEEE template)

- **Compiled PDF:** [Journal_Manuscript.pdf](Journal_Manuscript.pdf)
- **Source:** `main.tex` (IEEEtran, journal mode), `references.bib`, `figures/`
- **Target journal:** *IEEE Access* (IEEE journal LaTeX template, IEEEtran.cls)

## Overleaf
1. New Project → Upload Project → upload a zip of this folder (`main.tex`, `references.bib`, `figures/`).
2. Compiler: pdfLaTeX. Main document: `main.tex`. Recompile.
3. Download the PDF and save it here as `Journal_Manuscript.pdf`.

## Local build (Docker, no TeX install needed)
```bash
cd paper
docker run --rm -v "$PWD:/work" -w /work texlive/texlive:latest-small sh -c \
  "tlmgr install ieeetran courier times psnfss >/dev/null; pdflatex main; bibtex main; pdflatex main; pdflatex main"
cp main.pdf Journal_Manuscript.pdf
```

Section VII, *System Architecture, DevOps Pipeline & Reproducibility*, covers the PHP and Angular architecture, the Docker Compose setup, the decoupled and combined GitHub Actions pipelines, the AWS EC2 deployment metrics and the Ansible automation.
Update the EC2 column of Table III (`tbd`) after the live deployment (see `docs/AWS_EC2_DEPLOYMENT.md`).
