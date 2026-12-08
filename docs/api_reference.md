# REST API Reference

Interactive Swagger/OpenAPI documentation is available at `http://127.0.0.1:8000/docs` when running the FastAPI backend.

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Database connectivity and Ignav API key readiness check (never returns secret key) |
| `GET` | `/api/routes` | List Indian domestic routes (`?active_only=true\|false`) |
| `POST` | `/api/routes` | Add a new Indian domestic route (409 on duplicate) |
| `PUT` | `/api/routes/{route_id}` | Update route city names, active flag, or notes |
| `PATCH` | `/api/routes/{route_id}/activate` | Activate a route |
| `PATCH` | `/api/routes/{route_id}/deactivate` | Deactivate a route |
| `POST` | `/api/collect/ignav` | Query Ignav `POST /api/fares/one-way` (`market=IN`) and store valid observations |
| `POST` | `/api/collect/csv` | Upload `.csv` airfare observations (`source_type='csv'`) |
| `GET` | `/api/collect/csv/sample` | Download sample CSV template |
| `POST` | `/api/collect/synthetic` | Generate isolated synthetic benchmark dataset (`is_synthetic=true`) |
| `DELETE` | `/api/collect/synthetic` | Clear synthetic benchmark observations without touching real data |
| `GET` | `/api/collect/attempts` | List collection attempt audit logs |
| `GET` | `/api/observations` | List fare observations filtered by `source_scope`, `route_code`, `validity_status` |
| `POST` | `/api/cleaning/run` | Run auditable preprocessing, validation, and IQR/MAD outlier flagging |
| `GET` | `/api/cleaning/quality` | Retrieve data quality metrics, cleaning history, and excluded rows |
| `POST` | `/api/analytics/index` | Compute & optionally persist Arithmetic Mean and Jevons indices |
| `GET` | `/api/analytics/index` | Query Arithmetic Mean and Jevons indices without persisting |
| `GET` | `/api/analytics/outlier-sensitivity` | Compare indices across Unfiltered, IQR-cleaned, and MAD-cleaned subsets |
| `GET` | `/api/analytics/routes` | Route-wise average fares, airline comparison, and monthly trends |
| `GET` | `/api/dashboard/overview` | Aggregated KPIs and recent activity for the Overview Dashboard |
