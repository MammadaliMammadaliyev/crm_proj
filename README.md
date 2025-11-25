# Mini-CRM Lead Distribution System

A FastAPI-based system for automatically distributing leads between operators based on source-specific weights and operator load limits.

## Architecture

### Data Model

The system consists of 5 main entities:

1. **Operator** - Staff members who handle leads
   - `id`: Unique identifier
   - `name`: Operator name
   - `is_active`: Whether the operator can receive new contacts
   - `max_load`: Maximum number of active contacts an operator can handle

2. **Lead** - End clients who contact through various sources
   - `id`: Internal identifier
   - `external_id`: Unique external identifier (used to identify same lead across sources)
   - `name`, `phone`, `email`: Contact information
   - One lead can have multiple contacts from different sources

3. **Source** - Communication channels (bots, forms, etc.)
   - `id`: Unique identifier
   - `name`: Source name
   - `description`: Optional description

4. **SourceOperatorConfig** - Configuration for operator assignments per source
   - `source_id`: Reference to source
   - `operator_id`: Reference to operator
   - `weight`: Numerical weight determining the proportion of traffic

5. **Contact** - Individual interaction event
   - `lead_id`: Reference to lead
   - `source_id`: Reference to source
   - `operator_id`: Assigned operator (can be null if no operators available)
   - `is_active`: Whether contact is currently active (counts toward operator load)
   - `created_at`, `closed_at`: Timestamps

### Distribution Algorithm

When a new contact is created, the system:

1. **Lead Identification**
   - Searches for existing lead by `external_id`
   - Creates new lead if not found
   - This ensures same person contacting from different sources is recognized as one lead

2. **Operator Selection**
   - Queries `SourceOperatorConfig` for the given source
   - Filters operators by:
     - `is_active = True`
     - `current_load < max_load` (where current_load is count of active contacts)
   - If no suitable operators found, contact is created without assignment

3. **Weight-Based Distribution**
   - Uses **probabilistic weighted selection**
   - Each operator has a weight (competency/capacity) for each source
   - Selection probability = `operator_weight / sum_of_all_weights`
   - Example: Operator A (weight=10), Operator B (weight=30) → 25% and 75% probability
   - Implementation: Random selection with cumulative probability

4. **Load Management**
   - "Active load" = count of contacts where `is_active=True` and assigned to operator
   - When contact is closed, set `is_active=False` to free up capacity
   - Operators at max_load are excluded from selection pool

### Key Design Decisions

- **Lead uniqueness**: Based on `external_id` field - clients provide consistent identifier
- **Load calculation**: Only active contacts count toward limit (closed ones don't)
- **No operator available**: Contact created with `operator_id=NULL` (graceful degradation)
- **Distribution method**: Probabilistic (random weighted) for simplicity and fairness
- **Database**: SQLite with SQLAlchemy ORM (synchronous)

## Installation

### Requirements

- Python 3.11+
- pip

### Setup

#### Option 1: Quick Start (Recommended)

```bash
./start.sh
```

#### Option 2: Manual Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
uvicorn app.main:app --reload
```

#### Option 3: Docker

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`

Interactive API documentation: `http://localhost:8000/docs`

## API Endpoints

### Operators

- `POST /operators` - Create operator
- `GET /operators` - List all operators with current load
- `GET /operators/{id}` - Get operator details
- `PATCH /operators/{id}` - Update operator (name, max_load, is_active)

### Sources

- `POST /sources` - Create source
- `GET /sources` - List all sources
- `GET /sources/{id}` - Get source details

### Source-Operator Configuration

- `POST /source-operator-configs` - Assign operator to source with weight
- `GET /source-operator-configs` - List configurations (filterable by source_id or operator_id)

### Contacts

- `POST /contacts` - Create new contact (triggers automatic distribution)
  - Finds/creates lead by `external_id`
  - Assigns operator based on weights and availability
- `GET /contacts` - List contacts (filterable by lead_id, source_id, operator_id)

### Leads

- `GET /leads` - List all leads
- `GET /leads/{id}` - Get lead with all contacts

### Statistics

- `GET /stats/distribution` - View distribution statistics per operator and source

## Usage Example

```bash
# 1. Create operators
curl -X POST http://localhost:8000/operators \
  -H "Content-Type: application/json" \
  -d '{"name": "Operator A", "max_load": 5, "is_active": true}'

curl -X POST http://localhost:8000/operators \
  -H "Content-Type: application/json" \
  -d '{"name": "Operator B", "max_load": 10, "is_active": true}'

# 2. Create source
curl -X POST http://localhost:8000/sources \
  -H "Content-Type: application/json" \
  -d '{"name": "Telegram Bot", "description": "Main support bot"}'

# 3. Configure distribution (Operator A gets 25%, Operator B gets 75%)
curl -X POST http://localhost:8000/source-operator-configs \
  -H "Content-Type: application/json" \
  -d '{"source_id": 1, "operator_id": 1, "weight": 10}'

curl -X POST http://localhost:8000/source-operator-configs \
  -H "Content-Type: application/json" \
  -d '{"source_id": 1, "operator_id": 2, "weight": 30}'

# 4. Create contact (auto-assigns operator)
curl -X POST http://localhost:8000/contacts \
  -H "Content-Type: application/json" \
  -d '{
    "lead_external_id": "tg_12345",
    "source_id": 1,
    "lead_name": "John Doe",
    "lead_phone": "+1234567890",
    "message": "Hello, I need help"
  }'

# 5. View statistics
curl http://localhost:8000/stats/distribution
```

## Testing the Distribution

### Automated Tests

Run unit tests:
```bash
pytest tests/test_distribution.py -v
```

Or run all tests:
```bash
pytest tests/ -v
```

### Manual Testing

Use the example script to quickly populate the database:
```bash
# Make sure server is running first: uvicorn app.main:app --reload
python scripts/example_usage.py
```

To verify the weighted distribution works manually:

1. Create 2+ operators with different weights
2. Create many contacts (50-100)
3. Check statistics - distribution should approximate the weight ratios

Example: With weights 10 and 30, after 100 contacts you should see roughly 25 and 75 assignments.

## Database

SQLite database file `crm.db` is created automatically on first run.

To reset database: delete `crm.db` file and restart the application.

## Project Structure

```
tech_proj/
├── app/                    # Main application package
│   ├── __init__.py
│   ├── main.py            # FastAPI application and endpoints
│   ├── db/                # Database layer
│   │   ├── __init__.py
│   │   ├── database.py    # Database configuration
│   │   └── models.py      # SQLAlchemy ORM models
│   ├── schemas/           # Pydantic schemas
│   │   └── __init__.py    # Request/response validation schemas
│   ├── services/          # Business logic layer
│   │   └── __init__.py    # Distribution algorithm
│   └── api/               # API routes (for future expansion)
│       └── __init__.py
├── tests/                 # Test suite
│   ├── __init__.py
│   └── test_distribution.py
├── scripts/               # Utility scripts
│   └── example_usage.py   # Demo script
├── requirements.txt       # Python dependencies
├── Dockerfile            # Docker configuration
├── docker-compose.yml    # Docker Compose configuration
├── start.sh              # Quick start script
└── README.md             # This file
```

## Algorithm Complexity

- **Lead lookup**: O(1) - indexed by external_id
- **Operator selection**: O(N) where N = operators for source (typically < 10)
- **Load calculation**: O(M) where M = active contacts per operator
- **Weight selection**: O(N) - single pass through available operators

## Future Enhancements

- Async SQLAlchemy for better performance
- More sophisticated distribution algorithms (round-robin, least-loaded)
- Contact priority levels
- Operator skill tags/categories
- Historical analytics and reporting
- Webhook notifications on assignment
- Admin dashboard UI

