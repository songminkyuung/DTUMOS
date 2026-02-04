# Claude Desktop Integration

Connect DTUMOS with Claude Desktop for natural language simulation control.

## Prerequisites

1. Claude Desktop installed
2. DTUMOS installed (`pip install dtumos`)

## Configuration

### 1. Find Config File

The Claude Desktop config file location:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

### 2. Add DTUMOS Server

Edit the config file:

```json
{
  "mcpServers": {
    "dtumos": {
      "command": "dtumos-mcp",
      "args": [],
      "env": {
        "MAPBOX_TOKEN": "your_token_here"
      },
      "cwd": "/path/to/DTUMOS_v2"
    }
  }
}
```

### 3. Restart Claude Desktop

Close and reopen Claude Desktop to load the new configuration.

## Usage Examples

Once configured, you can interact with DTUMOS naturally:

### Running Simulations

> "Run a taxi simulation with 200 vehicles from 6pm to 8pm"

> "Simulate rush hour with 500 taxis using optimal dispatch"

### Analyzing Results

> "What were the results of the last simulation?"

> "Analyze the wait times from simulation_1"

> "How many passengers failed to get a ride?"

### Comparing Scenarios

> "Compare the 100-taxi simulation with the 200-taxi one"

> "Which scenario had better service levels?"

### Getting Help

> "What simulations have been run?"

> "What's the current configuration?"

## Troubleshooting

### Server Not Found

```
Error: MCP server 'dtumos' not found
```

**Solution**: Verify `dtumos-mcp` is in your PATH:
```bash
which dtumos-mcp  # macOS/Linux
where dtumos-mcp  # Windows
```

### Connection Failed

**Solution**: Check the `cwd` path points to a valid DTUMOS project directory.

### Simulation Errors

**Solution**: Ensure all data files exist:
```bash
ls data/etc/  # Should contain taxi data and boundary files
```
