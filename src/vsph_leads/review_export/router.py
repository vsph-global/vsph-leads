"""Local preview and disclosure endpoints; existing Host/Origin/CSRF middleware applies."""
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .contracts import ExportConfirmation, ExportRequest
from .service import StalePreview
from .serialization import ExcelCellTooLong

router = APIRouter(prefix='/api/exports', tags=['review-export'])
NO_STORE = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}


@router.post('/preview')
def preview(spec: ExportRequest, request: Request):
    try:
        result = request.app.state.review_export.preview(spec)
        return JSONResponse(result, headers=NO_STORE)
    except LookupError as exc:
        raise HTTPException(404, detail='No matching stored selection') from exc
    except ExcelCellTooLong as exc:
        raise HTTPException(409, detail={'code': 'excel_cell_limit', 'message': 'Some evidence exceeds Excel’s cell limit. Export CSV instead.'}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail='Export preview rejected; check scope, bounds and stored evidence') from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, detail='Stored export data unavailable') from exc


@router.post('/generate')
def generate(spec: ExportConfirmation, request: Request):
    try:
        result = request.app.state.review_export.generate(spec)
        return Response(result.data, media_type=result.media_type, headers={
            **NO_STORE, 'Content-Disposition': f'attachment; filename="{result.filename}"'})
    except StalePreview as exc:
        raise HTTPException(409, detail={'code': 'stale_preview', 'message': 'Refresh the export preview'}) from exc
    except ExcelCellTooLong as exc:
        raise HTTPException(409, detail={'code': 'excel_cell_limit', 'message': 'Some evidence exceeds Excel’s cell limit. Export CSV instead.'}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail='Export rejected; check confirmation and stored evidence') from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, detail='Stored export data unavailable') from exc
