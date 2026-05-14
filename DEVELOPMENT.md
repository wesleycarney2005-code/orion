# Development Guide - Orion

## Setup

1. **Clone and Install**
   ```bash
   git clone https://github.com/wesleycarney2005-code/orion.git
   cd orion
   npm install
   ```

2. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env with your Qwen Coder API key
   ```

3. **Start Development**
   ```bash
   npm run dev
   ```

## Using Qwen Coder

### Installation
- Install Qwen Coder VS Code extension
- Authenticate with your API key

### Features
- Code generation and completion
- Documentation generation
- Test case generation
- Bug detection and fixes
- Performance optimization suggestions

## Project Guidelines

- Write modular, reusable code
- Add JSDoc comments for functions
- Write tests for new features
- Follow ESLint rules
- Use Git branches for features

## File Structure

```
src/
├── index.js           # Main entry point
├── config/            # Configuration files
├── utils/             # Utility functions
├── services/          # Business logic
└── api/               # API routes (if applicable)

tests/
├── unit/              # Unit tests
└── integration/       # Integration tests

docs/
├── API.md             # API documentation
└── ARCHITECTURE.md    # Architecture overview
```

## Next Steps

1. [ ] Integrate Qwen Coder SDK
2. [ ] Build core assistant functionality
3. [ ] Create API endpoints
4. [ ] Add comprehensive tests
5. [ ] Deploy to production

---

Happy coding! 🚀
