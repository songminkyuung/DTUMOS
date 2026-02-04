# dtumos viz

Launch the visualization dashboard.

## Usage

```bash
dtumos viz [OPTIONS]
```

## Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `-m, --mode` | CHOICE | dev | Mode: `dev` (React dev server) or `serve` (simple HTTP) |
| `--no-browser` | FLAG | False | Don't open browser automatically |

## Examples

### Development Mode

```bash
dtumos viz --mode dev
```

Hot reloading enabled - changes to source files update automatically.

### Simple Server

```bash
dtumos viz --mode serve
```

No Node.js required. Uses Python's built-in HTTP server.

### Without Opening Browser

```bash
dtumos viz --no-browser
```

## Modes

| Mode | Requirements | Features |
|------|--------------|----------|
| `dev` | Node.js 18+ | Hot reload, debugging |
| `serve` | Python only | Simple, no setup |

## See Also

- [Visualization Guide](./visualization.md)
- [CLI Overview](./cli.md)
