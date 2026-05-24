# Contributing to Swing Scanner AI

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to the project.

## 🤝 Code of Conduct

Be respectful, inclusive, and constructive in all interactions.

## 🐛 Reporting Issues

Found a bug? Have a feature request? 

1. Check existing [GitHub Issues](../../issues) first
2. Create a new issue with:
   - **Title:** Clear, descriptive title
   - **Description:** What happened and expected behavior
   - **Steps to Reproduce:** Exact steps to reproduce (if bug)
   - **Screenshots:** If applicable
   - **Environment:** OS, Python version, library versions

## ✨ Contributing Code

### 1. Fork the Repository

```bash
# Click "Fork" on GitHub
git clone https://github.com/YOUR_USERNAME/swing-scanner.git
cd swing-scanner
```

### 2. Create Feature Branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b bugfix/issue-description
```

Branch naming convention:
- `feature/description` - New features
- `bugfix/description` - Bug fixes
- `docs/description` - Documentation
- `test/description` - Tests

### 3. Set Up Development Environment

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
pip install pytest pytest-cov flake8 black isort
```

### 4. Make Your Changes

- Write clean, readable code
- Follow [PEP 8](https://pep8.org/) style guide
- Add comments for complex logic
- Update docstrings

### 5. Format Your Code

```bash
# Auto-format with black
black .

# Sort imports
isort .

# Check for style issues
flake8 .
```

### 6. Write Tests

```bash
# Add tests for new features
pytest tests/ -v

# Check coverage
pytest --cov=swing_scanner tests/
```

**Test file naming:** `test_module_name.py`

Example:
```python
# tests/test_scoring.py
import pytest
from swing_scanner import scoring

def test_calculate_score():
    """Test score calculation"""
    score = scoring.calculate_score(factors={...})
    assert score >= 0
    assert score <= 160
```

### 7. Commit Your Changes

```bash
git add .
git commit -m "feature: Add support for custom scoring weights"
git commit -m "fix: Correct RSI calculation edge case"
git commit -m "docs: Update README with API examples"
```

Commit message format:
```
<type>: <subject>

<body (optional)>

<footer (optional)>
```

Types: `feature`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

### 8. Push to Your Fork

```bash
git push origin feature/your-feature-name
```

### 9. Create Pull Request

1. Go to your fork on GitHub
2. Click **Compare & pull request**
3. Fill in PR template:
   - **Title:** Clear description
   - **Description:** What changes and why
   - **Type:** Bug fix / Feature / Documentation
   - **Testing:** How to test the changes
   - **Screenshots:** If applicable

4. Click **Create pull request**

### 10. Address Review Feedback

- Respond to review comments
- Make requested changes
- Push updates (same branch, auto-updates PR)
- Re-request review

## 📋 PR Checklist

Before submitting PR, ensure:

- [ ] Code follows PEP 8 style guide
- [ ] Code formatted with `black` and `isort`
- [ ] No linting errors (`flake8`)
- [ ] Tests added/updated and passing
- [ ] Documentation updated
- [ ] No sensitive data in code
- [ ] Commits are well-documented
- [ ] PR description is clear

## 🎯 Priority Areas for Contribution

We especially welcome contributions in:

1. **Features:**
   - Additional technical indicators
   - Machine learning improvements
   - More trading strategies
   - Backtesting framework

2. **Documentation:**
   - Strategy explanations
   - API documentation
   - Usage examples
   - Troubleshooting guides

3. **Testing:**
   - Unit tests
   - Integration tests
   - End-to-end tests
   - Performance tests

4. **Infrastructure:**
   - Docker setup
   - CI/CD improvements
   - Database integration
   - Monitoring/logging

## 📦 Development Workflow

```
Your Fork → Feature Branch → Tests & Linting → PR → Review → Main Branch → Vercel Deploy
```

## 🚀 Release Process

Project maintainers will:
1. Review and merge PR
2. Update version in `pyproject.toml`
3. Create GitHub release
4. Deploy to Vercel

## 📚 Documentation

- Update [README.md](README.md) for user-facing changes
- Update [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for deployment changes
- Add docstrings for new functions
- Add comments for complex logic

## 💬 Questions?

- **Discussions:** Use [GitHub Discussions](../../discussions)
- **Issues:** Create an issue with `[question]` tag

## 🙌 Recognition

Contributors will be:
- Listed in project README
- Credited in release notes
- Acknowledged for major contributions

## ⚖️ License

By contributing, you agree your code will be under the MIT License.

---

**Happy Contributing! 🚀**

Thank you for helping make Swing Scanner AI better!
