# Contributing

Thank you for your interest in contributing to DTUMOS!

## Development Setup

```bash
# Clone
git clone https://github.com/DTUMOS/DTUMOS_v2.git
cd DTUMOS_v2

# Install with dev dependencies
pip install -e ".[all]"

# Run tests
pytest
```

## Code Style

We use:
- **Black** for formatting
- **Ruff** for linting
- **MyPy** for type checking

```bash
# Format
black src/

# Lint
ruff check src/

# Type check
mypy src/
```

## Pull Request Process

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Update documentation if needed
5. Submit a pull request

## Documentation

When adding new features, please update:

1. **CLAUDE.md** - Progress tracker
2. **docs/** - User guide (mdBook)
3. **README.md** - If it's a major feature

## Questions?

Open an issue on GitHub.
