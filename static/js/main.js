const appState = {
    currentData: [],
    headers: [],
    selectedFiles: [],
};

const printDesignerState = {
    isOpen: false,
    sourceHeaders: [],
    sourceRows: [],
    selectedHeaders: [],
    columnWidths: {},
    defaultColumnWidths: {},
    paperSize: 'A4',
    orientation: 'landscape',
    margin: 'default',
    textAlign: 'center',
    rowHeight: 28,
    fontSize: 12,
    paginationMode: 'auto',
    pageBreakMode: 'end-at',
    manualPageBreakInputs: [],
    manualPageBreaks: [],
    manualPageBreakItemStates: [],
    manualPageBreakWarnings: [],
    paginationError: '',
    dragHeader: '',
    previewVersion: 0,
    previewPageIndex: 0,
    isPrinting: false,
    showGridLines: true,
    showTableHeaderOnEachPage: true,
};

const PRINT_PAPER_SIZES = {
    A4: { width: 210, height: 297 },
    A3: { width: 297, height: 420 },
};

const PRINT_MARGIN_PRESETS = {
    narrow: 10,
    default: 18,
    wide: 25,
};

const PRINT_TEXT_WIDTH = 8;
const PRINT_CELL_PADDING = 28;
const PRINT_MIN_COLUMN_WIDTH = 60;
const PRINT_MAX_COLUMN_WIDTH = 360;
const PRINT_FONT_FAMILY = '"Microsoft YaHei", "Segoe UI", Arial, sans-serif';
const PRINT_FONT_SIZE = 12;
const PRINT_ROW_HEIGHT = 30;
const PRINT_TABLE_HEADER_HEIGHT = 36;
const PRINT_PAGE_HEADER_HEIGHT = 56;

function clamp(value, min, max) {
    return Math.min(Math.max(value, min), max);
}

function mmToPx(mm) {
    return (mm * 96) / 25.4;
}

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function getPrintPaperDefinition() {
    const paper = PRINT_PAPER_SIZES[printDesignerState.paperSize] || PRINT_PAPER_SIZES.A4;
    if (printDesignerState.orientation === 'portrait') {
        return { width: paper.width, height: paper.height };
    }
    return { width: paper.height, height: paper.width };
}

function getPrintableWidthPx() {
    const paper = getPrintPaperDefinition();
    const marginMm = PRINT_MARGIN_PRESETS[printDesignerState.margin] || PRINT_MARGIN_PRESETS.default;
    const printableWidthMm = Math.max(paper.width - marginMm * 2, 0);
    return mmToPx(printableWidthMm);
}

function getPrintableHeightPx() {
    const paper = getPrintPaperDefinition();
    const marginMm = PRINT_MARGIN_PRESETS[printDesignerState.margin] || PRINT_MARGIN_PRESETS.default;
    const printableHeightMm = Math.max(paper.height - marginMm * 2, 0);
    return mmToPx(printableHeightMm);
}

function getColumnTextLength(header, rows) {
    let longest = String(header || '').length;
    rows.forEach((row) => {
        const value = String(row?.[header] ?? '');
        if (value.length > longest) {
            longest = value.length;
        }
    });
    return longest;
}

function calculateColumnWidth(header, rows) {
    const titleLength = String(header || '').length;
    const contentLength = getColumnTextLength(header, rows);
    const rawPreferred = Math.ceil(Math.max(titleLength, contentLength) * PRINT_TEXT_WIDTH + PRINT_CELL_PADDING);
    const minWidth = Math.max(PRINT_MIN_COLUMN_WIDTH, Math.ceil(titleLength * 7 + 24));
    const maxWidth = Math.max(minWidth + 40, Math.min(PRINT_MAX_COLUMN_WIDTH, Math.ceil(rawPreferred * 1.5)));
    const preferredWidth = clamp(rawPreferred, minWidth, maxWidth);

    return {
        minWidth,
        preferredWidth,
        maxWidth,
        width: preferredWidth,
    };
}

function calculateAverageWidth(headers, rows) {
    if (!headers.length) return 0;
    const printableWidth = getPrintableWidthPx();
    const paddingReserve = Math.max((headers.length + 1) * 2, 0);
    const average = Math.floor((printableWidth - paddingReserve) / headers.length);
    const firstHeader = headers[0];
    const metrics = calculateColumnWidth(firstHeader, rows);
    return clamp(average || metrics.preferredWidth, metrics.minWidth, metrics.maxWidth);
}

function buildAutoPageBreaks(totalRows, rowsPerPage) {
    if (totalRows <= 0 || rowsPerPage <= 0) return [];

    const breaks = [];
    for (let rowIndex = rowsPerPage; rowIndex < totalRows; rowIndex += rowsPerPage) {
        breaks.push(rowIndex);
    }
    return breaks;
}

function getPageBreakDefaultItem(mode = 'end-at') {
    return {
        mode: mode === 'row-count' ? 'row-count' : 'end-at',
        value: '',
    };
}

function normalizePrintPageBreakInputs(inputs, totalRows, rowsPerPage) {
    const sourceItems = Array.isArray(inputs) ? inputs : [];
    const parsedBreaks = [];
    const itemStates = [];
    const errors = [];
    let previousBreak = 0;

    sourceItems.forEach((rawItem, index) => {
        const item = rawItem && typeof rawItem === 'object'
            ? rawItem
            : getPageBreakDefaultItem();
        const mode = item.mode === 'row-count' ? 'row-count' : 'end-at';
        const rawValue = String(item.value ?? '').trim();
        const itemState = {
            mode,
            value: rawValue,
            breakRow: null,
            pageRows: null,
            error: '',
            warning: '',
        };

        if (!rawValue) {
            itemStates.push(itemState);
            return;
        }

        if (!/^\d+$/.test(rawValue)) {
            itemState.error = `请输入正整数`;
            errors.push(`第 ${index + 1} 项分页位置必须是正整数`);
            itemStates.push(itemState);
            return;
        }

        const numericValue = Number(rawValue);
        if (!Number.isInteger(numericValue) || numericValue <= 0) {
            itemState.error = `请输入大于 0 的整数`;
            errors.push(`第 ${index + 1} 项分页位置必须大于 0`);
            itemStates.push(itemState);
            return;
        }

        const breakRow = mode === 'row-count'
            ? previousBreak + numericValue
            : numericValue;
        const pageRows = breakRow - previousBreak;

        if (breakRow <= previousBreak) {
            itemState.error = '分页位置必须递增';
            errors.push(`第 ${index + 1} 项分页位置必须递增`);
            itemStates.push(itemState);
            return;
        }

        if (totalRows > 0 && breakRow >= totalRows) {
            itemState.error = `分页位置必须小于总数据量 ${totalRows}`;
            errors.push(`第 ${index + 1} 项分页位置必须小于总数据量 ${totalRows}`);
            itemStates.push(itemState);
            return;
        }

        if (rowsPerPage > 0 && pageRows > rowsPerPage) {
            itemState.warning = `已超过当前页面最大容量（${rowsPerPage}行）`;
        }

        itemState.breakRow = breakRow;
        itemState.pageRows = pageRows;
        parsedBreaks.push(breakRow);
        previousBreak = breakRow;
        itemStates.push(itemState);
    });

    return {
        valid: errors.length === 0,
        breaks: parsedBreaks,
        error: errors[0] || '',
        itemStates,
    };
}

function buildPageRanges(totalRows, breakRows) {
    if (totalRows <= 0) return [];

    const ranges = [];
    let startRow = 1;

    breakRows.forEach((breakRow) => {
        const endRow = clamp(Number(breakRow) || 0, startRow, totalRows);
        if (endRow < startRow) return;
        ranges.push({
            startRow,
            endRow,
            count: endRow - startRow + 1,
        });
        startRow = endRow + 1;
    });

    if (startRow <= totalRows) {
        ranges.push({
            startRow,
            endRow: totalRows,
            count: totalRows - startRow + 1,
        });
    }

    return ranges;
}

function calculatePrintLayout() {
    const selectedHeaders = printDesignerState.selectedHeaders.filter((header) =>
        printDesignerState.sourceHeaders.includes(header)
    );
    const selectedRows = printDesignerState.sourceRows || [];
    const totalRows = selectedRows.length;
    const printableWidth = getPrintableWidthPx();
    const printableHeight = getPrintableHeightPx();
    const marginMm = PRINT_MARGIN_PRESETS[printDesignerState.margin] || PRINT_MARGIN_PRESETS.default;
    const columnConfigs = selectedHeaders.map((header) => {
        const metrics = calculateColumnWidth(header, selectedRows);
        const width = clamp(printDesignerState.columnWidths[header] ?? metrics.width, metrics.minWidth, metrics.maxWidth);
        return {
            header,
            ...metrics,
            width,
        };
    });
    const totalColumnWidth = columnConfigs.reduce((sum, column) => sum + column.width, 0);
    // 自动缩放以适应页面宽度
    const scale = totalColumnWidth > 0 ? Math.min(1, printableWidth / totalColumnWidth) : 1;

    const rowHeight = Math.max(18, Number(printDesignerState.rowHeight) || 28);
    const fontSize = Math.max(8, Number(printDesignerState.fontSize) || 12);
    const rowsPerPage = totalRows > 0
        ? Math.max(1, Math.floor(Math.max(printableHeight - PRINT_TABLE_HEADER_HEIGHT, 0) / rowHeight))
        : 0;
    const autoPageBreaks = buildAutoPageBreaks(totalRows, rowsPerPage);
    const manualValidation = normalizePrintPageBreakInputs(printDesignerState.manualPageBreakInputs || [], totalRows, rowsPerPage);
    printDesignerState.manualPageBreaks = manualValidation.breaks;
    printDesignerState.manualPageBreakItemStates = manualValidation.itemStates;
    printDesignerState.paginationError = printDesignerState.paginationMode === 'manual' && !manualValidation.valid
        ? manualValidation.error
        : '';
    const pageBreaks = printDesignerState.paginationMode === 'manual'
        ? printDesignerState.manualPageBreaks
        : autoPageBreaks;
    const pageRanges = buildPageRanges(totalRows, pageBreaks);
    const totalPages = totalRows > 0 ? pageRanges.length : 0;
    if (totalPages > 0) {
        printDesignerState.previewPageIndex = clamp(printDesignerState.previewPageIndex, 0, totalPages - 1);
    } else {
        printDesignerState.previewPageIndex = 0;
    }

    return {
        paper: getPrintPaperDefinition(),
        paperSize: printDesignerState.paperSize,
        orientation: printDesignerState.orientation,
        printableWidth,
        printableHeight,
        marginMm,
        columnConfigs,
        totalColumnWidth,
        scale,
        rowsPerPage,
        totalRows,
        textAlign: printDesignerState.textAlign,
        fontFamily: PRINT_FONT_FAMILY,
        fontSize: fontSize,
        rowHeight,
        tableHeaderHeight: PRINT_TABLE_HEADER_HEIGHT,
        pageHeaderHeight: PRINT_PAGE_HEADER_HEIGHT,
        selectedHeaders,
        sourceHeaders: printDesignerState.sourceHeaders,
        selectedRows,
        paginationMode: printDesignerState.paginationMode,
        manualPageBreaks: [...printDesignerState.manualPageBreaks],
        pageBreaks,
        pageRanges,
        totalPages,
        currentPageIndex: printDesignerState.previewPageIndex,
        paginationError: printDesignerState.paginationError,
            showGridLines: printDesignerState.showGridLines,
        showTableHeaderOnEachPage: printDesignerState.showTableHeaderOnEachPage,
    };
}

function createPrintDesignerStateFromCurrentData() {
    const headers = Array.isArray(appState.headers) ? [...appState.headers] : [];
    const rows = Array.isArray(appState.currentData) ? [...appState.currentData] : [];
    const columnWidths = {};
    const defaultColumnWidths = {};

    headers.forEach((header) => {
        const metrics = calculateColumnWidth(header, rows);
        columnWidths[header] = metrics.width;
        defaultColumnWidths[header] = metrics.width;
    });

    printDesignerState.sourceHeaders = headers;
    printDesignerState.sourceRows = rows;
    printDesignerState.selectedHeaders = [...headers];
    printDesignerState.columnWidths = columnWidths;
    printDesignerState.defaultColumnWidths = defaultColumnWidths;
    printDesignerState.dragHeader = '';

    printDesignerState.textAlign = printDesignerState.textAlign || 'center';
    printDesignerState.rowHeight = Number.isFinite(Number(printDesignerState.rowHeight))
        ? clamp(Number(printDesignerState.rowHeight), 18, 80)
        : 28;
    printDesignerState.paginationMode = printDesignerState.paginationMode || 'auto';
    printDesignerState.pageBreakMode = printDesignerState.pageBreakMode || 'end-at';
    printDesignerState.manualPageBreakInputs = Array.isArray(printDesignerState.manualPageBreakInputs)
        ? [...printDesignerState.manualPageBreakInputs]
        : [];
    printDesignerState.manualPageBreaks = Array.isArray(printDesignerState.manualPageBreaks)
        ? [...printDesignerState.manualPageBreaks]
        : [];
    printDesignerState.manualPageBreakItemStates = Array.isArray(printDesignerState.manualPageBreakItemStates)
        ? [...printDesignerState.manualPageBreakItemStates]
        : [];
    printDesignerState.paginationError = '';
    printDesignerState.previewPageIndex = Number.isFinite(Number(printDesignerState.previewPageIndex))
        ? Number(printDesignerState.previewPageIndex)
        : 0;
    printDesignerState.showGridLines = printDesignerState.showGridLines !== false;
    printDesignerState.showTableHeaderOnEachPage = printDesignerState.showTableHeaderOnEachPage !== false;

}

function ensurePrintDesignerState() {
    const headers = Array.isArray(appState.headers) ? appState.headers : [];
    const needsReset =
        printDesignerState.sourceHeaders.length !== headers.length ||
        headers.some((header, index) => printDesignerState.sourceHeaders[index] !== header);

    if (needsReset) {
        createPrintDesignerStateFromCurrentData();
    }
}

function syncPrintDesignerStateToCurrentData() {
    if (!printDesignerState.isOpen) return;

    const headers = Array.isArray(appState.headers) ? [...appState.headers] : [];
    const rows = Array.isArray(appState.currentData) ? [...appState.currentData] : [];
    const previousWidths = { ...printDesignerState.columnWidths };
    const previousDefaults = { ...printDesignerState.defaultColumnWidths };
    const previousSelected = [...printDesignerState.selectedHeaders];
    const nextColumnWidths = {};
    const nextDefaultColumnWidths = {};

    headers.forEach((header) => {
        const metrics = calculateColumnWidth(header, rows);
        nextDefaultColumnWidths[header] = metrics.width;
        nextColumnWidths[header] = previousWidths[header] ?? metrics.width;
    });

    const nextSelectedHeaders = previousSelected.filter((header) => headers.includes(header));
    headers.forEach((header) => {
        if (!nextSelectedHeaders.includes(header)) {
            nextSelectedHeaders.push(header);
        }
    });

    printDesignerState.sourceHeaders = headers;
    printDesignerState.sourceRows = rows;
    printDesignerState.selectedHeaders = nextSelectedHeaders;
    printDesignerState.columnWidths = nextColumnWidths;
    printDesignerState.defaultColumnWidths = nextDefaultColumnWidths;

    Object.keys(previousDefaults).forEach((header) => {
        if (!(header in nextDefaultColumnWidths) && !(header in nextColumnWidths)) {
            delete printDesignerState.columnWidths[header];
        }
    });
}

function reorderArrayItem(items, fromIndex, toIndex) {
    const nextItems = [...items];
    const [movedItem] = nextItems.splice(fromIndex, 1);
    nextItems.splice(toIndex, 0, movedItem);
    return nextItems;
}

function buildPrintDesignerPreviewDocument(layout, options = {}) {
    const headers = layout.selectedHeaders;
    const rows = layout.selectedRows;
    const pageRanges = layout.pageRanges || [];
    const headerCells = headers.map((header, index) => `<col style="width:${layout.columnConfigs[index].width}px">`).join('');
    const showDecorations = (options.mode || 'preview') !== 'final';
    const showGridLines = printDesignerState.showGridLines !== false;
    const showTableHeaderOnEachPage = printDesignerState.showTableHeaderOnEachPage !== false;
    const gridBorder = showGridLines ? '1px solid var(--print-border)' : 'none';
    const alignStyle = layout.textAlign === 'left'
        ? 'left'
        : layout.textAlign === 'right'
            ? 'right'
            : 'center';
    const pagesHtml = pageRanges.length
        ? pageRanges.map((range, pageIndex) => {
            const pageRows = rows.slice(range.startRow - 1, range.endRow);
            const rowHtml = pageRows.length
                ? pageRows.map((row) => `
                    <tr>
                        ${headers.map((header) => `<td title="${escapeHtml(row?.[header] ?? '')}">${escapeHtml(row?.[header] ?? '')}</td>`).join('')}
                    </tr>
                `).join('')
                : `
                    <tr>
                        <td class="print-empty-state" colspan="${Math.max(headers.length, 1)}">暂无可打印数据</td>
                    </tr>
                `;

            const headerRow = showTableHeaderOnEachPage ? `
                                <thead>
                                    <tr>
                                        ${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join('')}
                                    </tr>
                                </thead>
                            ` : '';

            const metaHtml = showDecorations ? `
                    <div class="print-page-meta">
                        <div>
                            <div class="print-page-title">打印预览</div>
                            <div class="print-page-subtitle">第 ${pageIndex + 1} / ${pageRanges.length} 页 · ${escapeHtml(range.startRow)}~${escapeHtml(range.endRow)} · 共 ${escapeHtml(range.count)} 条</div>
                        </div>
                        <div class="print-page-badge">${escapeHtml(layout.paper.width)}mm × ${escapeHtml(layout.paper.height)}mm</div>
                    </div>
                ` : '';

            return `
                <section class="print-page" id="print-page-${pageIndex + 1}">
                    ${metaHtml}
                    <div class="print-table-wrap">
                        <table>
                            <colgroup>
                                ${headerCells}
                            </colgroup>
                            ${headerRow}
                            <tbody>
                                ${rowHtml}
                            </tbody>
                        </table>
                    </div>
                </section>
            `;
        }).join('')
        : `
            <section class="print-page print-page--empty" id="print-page-1">
                ${showDecorations ? `
                <div class="print-page-meta">
                    <div>
                        <div class="print-page-title">打印预览</div>
                        <div class="print-page-subtitle">暂无可打印数据</div>
                    </div>
                    <div class="print-page-badge">0 条</div>
                </div>
                ` : ''}
                <div class="print-table-wrap">
                    <table>
                        <colgroup>
                            ${headerCells}
                        </colgroup>
                        <tbody>
                            <tr>
                                <td class="print-empty-state" colspan="${Math.max(headers.length, 1)}">暂无可打印数据</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </section>
        `;

    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        :root {
            --print-page-width: ${layout.printableWidth}px;
            --print-scale: ${layout.scale.toFixed(3)};
            --print-border: #D9DDE5;
            --print-text: #1D2129;
            --print-subtle: #86909C;
            --print-fill: #F8FAFD;
            --print-accent: #1677FF;
        }
        * { box-sizing: border-box; }
        html, body {
            margin: 0;
            padding: 0;
            width: 100%;
            background: #F3F5F7;
            color: var(--print-text);
            font-family: ${layout.fontFamily};
            font-size: ${layout.fontSize}px;
        }
        body {
            overflow: auto;
        }
        .print-page-stack {
            display: flex;
            flex-direction: column;
            gap: 16px;
            min-height: 100vh;
            padding: 16px;
        }
        .print-page-card {
            width: calc(var(--print-page-width) * 1px);
            transform: scale(var(--print-scale));
            transform-origin: top left;
            background: #FFFFFF;
            border: 1px solid var(--print-border);
            box-shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
            border-radius: 10px;
            padding: 18px;
        }
        .print-page {
            width: 100%;
            background: #FFFFFF;
            border: 1px solid var(--print-border);
            box-shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
            border-radius: 10px;
            padding: 18px;
            break-after: page;
            page-break-after: always;
        }
        .print-page:last-child {
            break-after: auto;
            page-break-after: auto;
        }
        .print-page--empty {
            break-after: auto;
            page-break-after: auto;
        }
        .print-page-meta {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            align-items: center;
            margin-bottom: 14px;
            padding-bottom: 10px;
            border-bottom: 1px solid var(--print-border);
        }
        .print-page-title {
            font-size: 18px;
            font-weight: 700;
        }
        .print-page-subtitle {
            font-size: 12px;
            color: var(--print-subtle);
            margin-top: 4px;
        }
        .print-page-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 6px 10px;
            border-radius: 999px;
            background: #EDF4FF;
            color: var(--print-accent);
            font-size: 12px;
            white-space: nowrap;
        }
        .print-table-wrap {
            width: 100%;
            overflow: hidden;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            font-size: ${layout.fontSize}px;
        }
        th, td {
            border: ${gridBorder};
            padding: 0 10px;
            vertical-align: top;
            word-break: break-word;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            text-align: ${alignStyle};
            height: ${layout.rowHeight}px;
            line-height: ${layout.rowHeight - 8}px;
        }
        th {
            background: var(--print-fill);
            font-weight: 700;
            height: ${layout.tableHeaderHeight}px;
            line-height: ${layout.tableHeaderHeight - 8}px;
        }
        .print-empty-state {
            text-align: center;
            color: var(--print-subtle);
            padding: 24px 10px;
        }
        .print-page-warning {
            margin-top: 12px;
            padding: 10px 12px;
            border-radius: 8px;
            background: #FFF7E6;
            border: 1px solid #FFD591;
            font-size: 12px;
            color: #8C5A00;
        }
        @page {
            size: ${layout.paper.width}mm ${layout.paper.height}mm;
            margin: ${layout.marginMm}mm;
        }
        @media print {
            body {
                background: #FFFFFF;
            }
            .print-page-card {
                display: none;
            }
            .print-page-stack {
                padding: 0;
            }
            .print-page {
                box-shadow: none;
                border: none;
                border-radius: 0;
                transform: none;
            }
        }
    </style>
</head>
<body>
    <div class="print-page-stack">
        ${pagesHtml}
        ${showDecorations ? `
        <div class="print-page-card">
            <div class="print-page-warning">
                ${layout.totalColumnWidth > layout.printableWidth
                    ? `⚠ 当前已超出可打印区域，超出约 ${Math.max(Math.round(layout.totalColumnWidth - layout.printableWidth), 0)}px`
                    : '✓ 当前可以完整打印一页宽'}
            </div>
        </div>
        ` : ''}
    </div>
</body>
</html>`;
}

function renderPrintDesignerPreview(layout) {
    const frame = document.getElementById('printDesignerPreviewFrame');
    if (!frame) return;
    printDesignerState.previewVersion += 1;
    const targetPageIndex = clamp(layout.currentPageIndex || 0, 0, Math.max(layout.totalPages - 1, 0));
    const nextDocument = buildPrintDesignerPreviewDocument({
        ...layout,
        previewVersion: printDesignerState.previewVersion,
    });
    frame.onload = () => {
        try {
            const doc = frame.contentDocument || frame.contentWindow?.document;
            if (!doc) return;
            const targetPage = doc.getElementById(`print-page-${targetPageIndex + 1}`);
            if (targetPage && typeof targetPage.scrollIntoView === 'function') {
                targetPage.scrollIntoView({ block: 'start', inline: 'nearest' });
            }
        } catch (error) {
            // Ignore scroll synchronization issues in preview.
        }
    };
    window.requestAnimationFrame(() => {
        frame.srcdoc = nextDocument;
    });
}

function renderPrintDesignerPagination(layout, rebuildList = true) {
    const modeInputs = document.querySelectorAll('input[name="printPaginationMode"]');
    const breakList = document.getElementById('printPageBreakList');
    const breakError = document.getElementById('printPageBreakError');
    const previewInfo = document.getElementById('printPreviewPageInfo');
    const previewPrevBtn = document.getElementById('printPreviewPrevBtn');
    const previewNextBtn = document.getElementById('printPreviewNextBtn');
    const paginationSummary = document.getElementById('printPaginationSummary');

    modeInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.paginationMode;
    });

    if (breakError) {
        breakError.textContent = printDesignerState.paginationError || '';
        breakError.style.display = printDesignerState.paginationError ? 'block' : 'none';
    }

    if (previewInfo) {
        if (layout.totalPages > 0) {
            previewInfo.textContent = `第 ${Math.min(layout.currentPageIndex + 1, layout.totalPages)} / ${layout.totalPages} 页`;
        } else {
            previewInfo.textContent = '第 0 / 0 页';
        }
    }

    if (previewPrevBtn) {
        previewPrevBtn.disabled = layout.totalPages <= 1 || layout.currentPageIndex <= 0;
    }
    if (previewNextBtn) {
        previewNextBtn.disabled = layout.totalPages <= 1 || layout.currentPageIndex >= layout.totalPages - 1;
    }

    if (paginationSummary) {
        paginationSummary.innerHTML = layout.paginationMode === 'manual'
            ? `
                <div class="print-pagination-summary-item">当前使用手动分页，已保存 ${layout.manualPageBreaks.length} 个分页位置。</div>
                <div class="print-pagination-summary-item">自动模式会根据可打印高度和固定行高实时计算分页。</div>
            `
            : `
                <div class="print-pagination-summary-item">当前使用自动分页，系统会根据纸张、边距、字体和固定行高实时切分页面。</div>
            `;
    }

    if (!breakList) return;

    if (!rebuildList) {
        const itemStates = printDesignerState.manualPageBreakItemStates || [];
        breakList.querySelectorAll('.print-page-break-item').forEach((itemElement) => {
            const index = Number(itemElement.dataset.index);
            const itemState = Number.isInteger(index) ? itemStates[index] || {} : {};
            const warningElement = itemElement.querySelector('.print-page-break-warning');
            const errorElement = itemElement.querySelector('.print-page-break-error');
            if (warningElement) {
                warningElement.textContent = itemState.warning || '';
                warningElement.style.display = itemState.warning ? 'block' : 'none';
            }
            if (errorElement) {
                errorElement.textContent = itemState.error || '';
                errorElement.style.display = itemState.error ? 'block' : 'none';
            }
        });
        return;
    }

    if (printDesignerState.paginationMode !== 'manual') {
        breakList.innerHTML = '<div class="print-pagination-hint">自动分页模式下无需填写分页位置，系统会实时按固定行高计算。</div>';
        return;
    }

    if (printDesignerState.manualPageBreakInputs.length === 0) {
        printDesignerState.manualPageBreakInputs = [getPageBreakDefaultItem(printDesignerState.pageBreakMode)];
    }

    const itemStates = printDesignerState.manualPageBreakItemStates || [];
    breakList.innerHTML = printDesignerState.manualPageBreakInputs.map((item, index) => {
        const mode = item?.mode === 'row-count' ? 'row-count' : 'end-at';
        const value = item?.value ?? '';
        const itemState = itemStates[index] || {};
        const label = mode === 'row-count' ? '本页打印' : '结束于第';
        const suffix = mode === 'row-count' ? '行' : '条';
        const placeholder = mode === 'row-count' ? '例如 15' : '例如 25';
        const warningHtml = itemState.warning ? `<div class="print-page-break-warning">${escapeHtml(itemState.warning)}</div>` : '';
        const errorHtml = itemState.error ? `<div class="print-page-break-error">${escapeHtml(itemState.error)}</div>` : '';

        return `
        <div class="print-page-break-item" data-index="${index}">
            <div class="print-page-break-title">第 ${index + 1} 页分页位置</div>
            <div class="print-page-break-mode">
                <label class="print-setting-option"><input type="radio" name="printPageBreakMode_${index}" value="end-at" ${mode === 'end-at' ? 'checked' : ''} onchange="setPrintPageBreakMode(${index}, this.value)"> 结束于第 N 条</label>
                <label class="print-setting-option"><input type="radio" name="printPageBreakMode_${index}" value="row-count" ${mode === 'row-count' ? 'checked' : ''} onchange="setPrintPageBreakMode(${index}, this.value)"> 本页打印 N 行</label>
            </div>
            <div class="print-page-break-row">
                <span class="print-page-break-prefix">${label}</span>
                <input
                    class="print-number-input print-page-break-input"
                    type="number"
                    min="1"
                    max="${Math.max(layout.rowsPerPage * 3, 1)}"
                    value="${escapeHtml(value)}"
                    placeholder="${escapeHtml(placeholder)}"
                    oninput="setPrintPageBreakInput(${index}, this.value)">
                <span class="print-page-break-suffix">${suffix}</span>
                <button class="toolbar-btn print-page-break-remove" type="button" onclick="removePrintPageBreakInput(${index})">删除</button>
            </div>
            ${warningHtml}
            ${errorHtml}
        </div>
    `;
    }).join('');
}

function renderPrintDesignerAnalysis(layout) {
    const analysis = document.getElementById('printAnalysisBody');
    if (!analysis) return;

    const paperLabel = `${layout.paperSize} ${layout.orientation === 'portrait' ? '纵向' : '横向'}`;
    const pageRanges = layout.pageRanges || [];
    const rangeHtml = pageRanges.length
        ? pageRanges.map((range, index) => `
            <div class="print-analysis-range-item">
                <span class="print-analysis-range-label">第 ${index + 1} 页</span>
                <span class="print-analysis-range-value">${range.startRow}~${range.endRow}</span>
            </div>
        `).join('')
        : '<div class="print-analysis-empty">暂无可打印数据</div>';

    analysis.innerHTML = `
        <div class="print-analysis-grid">
            <div class="print-analysis-card">
                <span class="print-analysis-label">纸张</span>
                <strong class="print-analysis-value">${paperLabel}</strong>
            </div>
            <div class="print-analysis-card">
                <span class="print-analysis-label">预计总页数</span>
                <strong class="print-analysis-value">${layout.totalPages} 页</strong>
            </div>
            <div class="print-analysis-card">
                <span class="print-analysis-label">每页最大容量</span>
                <strong class="print-analysis-value">${layout.rowsPerPage || 0} 条</strong>
            </div>
            <div class="print-analysis-card">
                <span class="print-analysis-label">当前数据</span>
                <strong class="print-analysis-value">${layout.totalRows} 条</strong>
            </div>
            <div class="print-analysis-card">
                <span class="print-analysis-label">可打印高度</span>
                <strong class="print-analysis-value">${Math.round(layout.printableHeight)}px</strong>
            </div>
            <div class="print-analysis-card">
                <span class="print-analysis-label">行高</span>
                <strong class="print-analysis-value">${layout.rowHeight}px</strong>
            </div>
        </div>
        <div class="print-analysis-meta">
            <span>表头高度：${layout.tableHeaderHeight}px</span>
            <span>页头高度：${layout.pageHeaderHeight}px</span>
            <span>字体：${layout.fontFamily}</span>
            <span>字号：${layout.fontSize}px</span>
            <span>分页方式：${layout.paginationMode === 'manual' ? '手动分页' : '自动分页'}</span>
        </div>
        <div class="print-analysis-ranges">
            <div class="print-analysis-ranges-title">每页数据范围</div>
            <div class="print-analysis-ranges-list">${rangeHtml}</div>
        </div>
    `;
}

function updatePrintPreviewPageIndex(nextIndex) {
    const layout = calculatePrintLayout();
    if (layout.totalPages <= 0) return;
    printDesignerState.previewPageIndex = clamp(nextIndex, 0, layout.totalPages - 1);
    renderPrintDesigner();
}

function renderPrintDesignerFields(layout) {
    const list = document.getElementById('printFieldsList');
    if (!list) return;

    // 根据 sourceHeaders 中的排序渲染字段，确保拖拽后同步
    list.innerHTML = layout.sourceHeaders.map((header, index) => {
        const checked = layout.selectedHeaders.includes(header);
        return `
        <div class="print-field-item ${checked ? 'is-enabled' : 'is-disabled'}" draggable="true" data-header="${escapeHtml(header)}" data-index="${index}">
            <span class="print-field-drag-handle" aria-hidden="true">⋮⋮</span>
            <label class="print-field-check">
                <input type="checkbox" data-header="${escapeHtml(header)}" ${checked ? 'checked' : ''}>
                <span class="print-field-name">${escapeHtml(header)}</span>
            </label>
        </div>
    `;
    }).join('');

    // 绑定拖拽事件
    const items = list.querySelectorAll('.print-field-item');
    items.forEach((item) => {
        item.addEventListener('dragstart', handleFieldDragStart);
        item.addEventListener('dragover', handleFieldDragOver);
        item.addEventListener('drop', handleFieldDrop);
        item.addEventListener('dragend', handleFieldDragEnd);
    });
}

let dragSrcHeader = '';

function handleFieldDragStart(e) {
    dragSrcHeader = this.dataset.header;
    e.dataTransfer.effectAllowed = 'move';
    this.style.opacity = '0.5';
}

function handleFieldDragOver(e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
}

function handleFieldDrop(e) {
    e.preventDefault();
    const targetHeader = this.dataset.header;
    if (dragSrcHeader && dragSrcHeader !== targetHeader) {
        const sourceIndex = printDesignerState.sourceHeaders.indexOf(dragSrcHeader);
        const targetIndex = printDesignerState.sourceHeaders.indexOf(targetHeader);
        if (sourceIndex > -1 && targetIndex > -1) {
            reorderArrayInPlace(printDesignerState.sourceHeaders, sourceIndex, targetIndex);
            // 同步选中字段
            const selectedHeaders = [...printDesignerState.selectedHeaders];
            const srcIndexSelected = selectedHeaders.indexOf(dragSrcHeader);
            if (srcIndexSelected > -1) {
                const [moved] = selectedHeaders.splice(srcIndexSelected, 1);
                const newTargetIndex = selectedHeaders.indexOf(targetHeader);
                selectedHeaders.splice(newTargetIndex, 0, moved);
                printDesignerState.selectedHeaders = selectedHeaders;
            }
            // 同步列宽
            const columnWidths = { ...printDesignerState.columnWidths };
            const srcWidths = [...printDesignerState.sourceHeaders.slice(0, sourceIndex), ...printDesignerState.sourceHeaders.slice(sourceIndex + 1)];
            const targetWidths = [...printDesignerState.sourceHeaders.slice(0, targetIndex), ...printDesignerState.sourceHeaders.slice(targetIndex + 1)];
            if (sourceIndex < targetIndex) {
                // 源位置在前，目标位置在后，宽度的映射
                const srcKey = dragSrcHeader;
                const tgtKey = targetHeader;
                const temp = columnWidths[srcKey];
                delete columnWidths[srcKey];
                columnWidths[tgtKey] = temp;
            }
            printDesignerState.columnWidths = columnWidths;
            // 同步更新主界面表格的列顺序
            appState.headers = [...printDesignerState.sourceHeaders];
            // 触发重新渲染
            const layout = calculatePrintLayout();
            renderPrintDesigner();
        }
    }
    // 清除拖拽状态
    dragSrcHeader = '';
}

function handleFieldDragEnd(e) {
    this.style.opacity = '';
    dragSrcHeader = '';
}

function reorderArrayInPlace(arr, fromIndex, toIndex) {
    if (fromIndex === toIndex) return;
    const [movedItem] = arr.splice(fromIndex, 1);
    arr.splice(toIndex, 0, movedItem);
}

function renderPrintDesignerWidths(layout) {
    const body = document.getElementById('printWidthsBody');
    if (!body) return;

    // 只渲染已选中参与打印的字段，联动列宽设置
    body.innerHTML = layout.selectedHeaders.map((header) => {
        const metrics = calculateColumnWidth(header, printDesignerState.sourceRows);
        const width = clamp(printDesignerState.columnWidths[header] ?? metrics.width, metrics.minWidth, metrics.maxWidth);
        return `
        <tr data-header="${escapeHtml(header)}">
            <td>
                <div class="print-width-name">${escapeHtml(header)}</div>
                <div class="print-width-meta">min ${metrics.minWidth}px · 推荐 ${metrics.preferredWidth}px · max ${metrics.maxWidth}px</div>
            </td>
            <td>
                <input class="print-number-input print-width-input" type="number" min="${metrics.minWidth}" max="${metrics.maxWidth}" data-header="${escapeHtml(header)}" value="${Math.round(width)}">
            </td>
        </tr>
    `;
    }).join('');
}

function renderPrintDesignerSummary(layout) {
    const summary = document.getElementById('printWidthSummary');
    const meta = document.getElementById('printPreviewMeta');
    if (!summary) return;

    const totalWidth = Math.round(layout.totalColumnWidth);
    const printableWidth = Math.round(layout.printableWidth);
    const overflow = totalWidth - printableWidth;

    if (meta) {
        meta.textContent = `${layout.paper.width}mm × ${layout.paper.height}mm · ${layout.totalPages} 页 · ${layout.totalRows} 条`;
    }

    if (layout.selectedHeaders.length === 0) {
        summary.innerHTML = '<div class="print-width-status print-width-status--empty">请至少选择一个打印字段</div>';
        return;
    }

    if (overflow > 0) {
        summary.innerHTML = `
            <div class="print-width-status print-width-status--warn">
                ⚠ 当前已超出可打印区域
            </div>
            <div class="print-width-stat">当前纸张可打印宽度：${printableWidth}px</div>
            <div class="print-width-stat">当前所有列宽总和：${totalWidth}px</div>
            <div class="print-width-stat">超出：${overflow}px</div>
            <div class="print-width-tips">
                <span>✓ 自动缩放</span>
                <span>✓ 去掉部分字段</span>
                <span>✓ 使用更大的纸张</span>
                <span>✓ 调整列宽</span>
            </div>
        `;
        return;
    }

    summary.innerHTML = `
        <div class="print-width-status print-width-status--ok">
            ✓ 当前可以完整打印一页
        </div>
        <div class="print-width-stat">当前纸张可打印宽度：${printableWidth}px</div>
        <div class="print-width-stat">当前所有列宽总和：${totalWidth}px</div>
    `;
}

function renderPrintDesignerControls() {
    const paperInputs = document.querySelectorAll('input[name="printPaperSize"]');
    const orientationInputs = document.querySelectorAll('input[name="printOrientation"]');
    const marginInputs = document.querySelectorAll('input[name="printMargin"]');
    const alignInputs = document.querySelectorAll('input[name="printTextAlign"]');
    const paginationInputs = document.querySelectorAll('input[name="printPaginationMode"]');
    const rowHeightInput = document.getElementById('printRowHeightInput');

    paperInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.paperSize;
    });
    orientationInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.orientation;
    });
    marginInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.margin;
    });
    alignInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.textAlign;
    });
    paginationInputs.forEach((input) => {
        input.checked = input.value === printDesignerState.paginationMode;
    });

    if (rowHeightInput) {
        rowHeightInput.value = String(printDesignerState.rowHeight);
    }

    // 网格线选项
    const gridInputs = document.querySelectorAll('input[name="printShowGridLines"]');
    gridInputs.forEach((input) => {
        input.checked = input.value === String(printDesignerState.showGridLines);
    });

    // 每页表头选项
    const headerInputs = document.querySelectorAll('input[name="printShowTableHeader"]');
    headerInputs.forEach((input) => {
        input.checked = input.value === String(printDesignerState.showTableHeaderOnEachPage);
    });
}

function renderPrintDesigner() {
    if (!printDesignerState.isOpen) return;
    ensurePrintDesignerState();

    const layout = calculatePrintLayout();
    renderPrintDesignerControls();
    renderPrintDesignerFields(layout);
    renderPrintDesignerWidths(layout);
    renderPrintDesignerSummary(layout);
    renderPrintDesignerPagination(layout);
    renderPrintDesignerAnalysis(layout);
    renderPrintDesignerPreview(layout);
}

function openPrintDesigner() {
    if (appState.currentData.length === 0 || appState.headers.length === 0) {
        appendLog('暂无数据，请先上传 Excel 文件');
        return;
    }

    createPrintDesignerStateFromCurrentData();
    printDesignerState.isOpen = true;
    openModal('printDesignerModal');
    renderPrintDesigner();
}

function closePrintDesigner() {
    printDesignerState.isOpen = false;
    closeModal('printDesignerModal');
}

function setPrintPaperSize(value) {
    if (!value || !PRINT_PAPER_SIZES[value]) return;
    printDesignerState.paperSize = value;
    renderPrintDesigner();
}

function setPrintOrientation(value) {
    if (value !== 'portrait' && value !== 'landscape') return;
    printDesignerState.orientation = value;
    renderPrintDesigner();
}

function setPrintMargin(value) {
    if (!PRINT_MARGIN_PRESETS[value]) return;
    printDesignerState.margin = value;
    renderPrintDesigner();
}

function setPrintTextAlign(value) {
    if (!['left', 'center', 'right'].includes(value)) return;
    printDesignerState.textAlign = value;
    renderPrintDesigner();
}

function setPrintPaginationMode(value) {
    if (!['auto', 'manual'].includes(value)) return;
    printDesignerState.paginationMode = value;
    if (value === 'manual' && printDesignerState.manualPageBreakInputs.length === 0) {
        printDesignerState.manualPageBreakInputs = [getPageBreakDefaultItem(printDesignerState.pageBreakMode)];
    }
    renderPrintDesigner();
}

function setPrintShowGridLines(value) {
    printDesignerState.showGridLines = value === 'true';
    renderPrintDesigner();
}

function setPrintShowTableHeader(value) {
    printDesignerState.showTableHeaderOnEachPage = value === 'true';
    renderPrintDesigner();
}

function setPrintPageBreakMode(index, value) {
    if (!Number.isInteger(index) || index < 0) return;
    if (!['end-at', 'row-count'].includes(value)) return;
    const item = printDesignerState.manualPageBreakInputs[index] || getPageBreakDefaultItem();
    printDesignerState.manualPageBreakInputs[index] = {
        ...item,
        mode: value,
    };
    printDesignerState.pageBreakMode = value;
    renderPrintDesigner();
}

function setPrintPageBreakInput(index, value) {
    if (!Number.isInteger(index) || index < 0) return;
    const item = printDesignerState.manualPageBreakInputs[index] || getPageBreakDefaultItem();
    printDesignerState.manualPageBreakInputs[index] = {
        ...item,
        value,
    };
    const layout = calculatePrintLayout();
    renderPrintDesignerPagination(layout, false);
    renderPrintDesignerAnalysis(layout);
    renderPrintDesignerPreview(layout);
}

function addPrintPageBreakInput() {
    if (printDesignerState.paginationMode !== 'manual') {
        printDesignerState.paginationMode = 'manual';
    }
    printDesignerState.manualPageBreakInputs.push(getPageBreakDefaultItem(printDesignerState.pageBreakMode));
    renderPrintDesigner();
}

function removePrintPageBreakInput(index) {
    if (!Number.isInteger(index) || index < 0) return;
    if (printDesignerState.manualPageBreakInputs.length <= 1) {
        printDesignerState.manualPageBreakInputs = [getPageBreakDefaultItem(printDesignerState.pageBreakMode)];
    } else {
        printDesignerState.manualPageBreakInputs.splice(index, 1);
    }
    const layout = calculatePrintLayout();
    renderPrintDesignerPagination(layout);
    renderPrintDesignerAnalysis(layout);
    renderPrintDesignerPreview(layout);
}

function setPrintRowHeight(value) {
    if (String(value).trim() === '') return;
    const parsedValue = Number(value);
    if (!Number.isFinite(parsedValue)) return;
    printDesignerState.rowHeight = clamp(parsedValue, 18, 80);
    renderPrintDesigner();
}

function setPrintFontSize(value) {
    if (String(value).trim() === '') return;
    const parsedValue = Number(value);
    if (!Number.isFinite(parsedValue)) return;
    printDesignerState.fontSize = clamp(parsedValue, 8, 36);
    const layout = calculatePrintLayout();
    renderPrintDesigner();
}

function setPrintFieldEnabled(header, enabled) {
    if (!header) return;
    if (enabled) {
        if (!printDesignerState.selectedHeaders.includes(header)) {
            printDesignerState.selectedHeaders.push(header);
        }
    } else {
        printDesignerState.selectedHeaders = printDesignerState.selectedHeaders.filter((item) => item !== header);
    }
    renderPrintDesigner();
}

function selectAllPrintFields() {
    printDesignerState.selectedHeaders = [...printDesignerState.sourceHeaders];
    renderPrintDesigner();
}

function clearAllPrintFields() {
    printDesignerState.selectedHeaders = [];
    renderPrintDesigner();
}

function updatePrintColumnWidth(header, value) {
    if (!header) return;
    if (String(value).trim() === '') return;
    const metrics = calculateColumnWidth(header, printDesignerState.sourceRows);
    const parsedValue = Number(value);
    if (!Number.isFinite(parsedValue)) return;
    const nextWidth = clamp(parsedValue, metrics.minWidth, metrics.maxWidth);
    printDesignerState.columnWidths[header] = nextWidth;
    const layout = calculatePrintLayout();
    renderPrintDesignerSummary(layout);
    renderPrintDesignerPreview(layout);
}

function autoCalcPrintWidths() {
    printDesignerState.sourceHeaders.forEach((header) => {
        const metrics = calculateColumnWidth(header, printDesignerState.sourceRows);
        printDesignerState.columnWidths[header] = metrics.width;
    });
    renderPrintDesigner();
}

function averagePrintWidths() {
    const headers = printDesignerState.selectedHeaders.length > 0
        ? printDesignerState.selectedHeaders
        : printDesignerState.sourceHeaders;
    if (!headers.length) return;

    const sharedWidth = calculateAverageWidth(headers, printDesignerState.sourceRows);
    headers.forEach((header) => {
        const metrics = calculateColumnWidth(header, printDesignerState.sourceRows);
        printDesignerState.columnWidths[header] = clamp(sharedWidth, metrics.minWidth, metrics.maxWidth);
    });
    renderPrintDesigner();
}

function restoreDefaultPrintWidths() {
    printDesignerState.sourceHeaders.forEach((header) => {
        printDesignerState.columnWidths[header] = printDesignerState.defaultColumnWidths[header] || calculateColumnWidth(header, printDesignerState.sourceRows).width;
    });
    renderPrintDesigner();
}

function refreshPrintDesignerPreview() {
    renderPrintDesigner();
}

function goToPrintPreviewPage(step) {
    const layout = calculatePrintLayout();
    if (layout.totalPages <= 0) return;
    const nextIndex = clamp((printDesignerState.previewPageIndex || 0) + step, 0, layout.totalPages - 1);
    printDesignerState.previewPageIndex = nextIndex;
    renderPrintDesigner();
}

function printPrintDesignerFinalDocument() {
    // 防止打印死循环：如果已在打印中，直接退出
    if (printDesignerState.isPrinting) {
        return;
    }
    printDesignerState.isPrinting = true;

    const frame = document.getElementById('printDesignerPreviewFrame');
    if (!frame || !frame.contentWindow) {
        printDesignerState.isPrinting = false;
        appendLog('打印预览尚未准备好');
        return;
    }

    const layout = calculatePrintLayout();
    if (layout.paginationMode === 'manual' && printDesignerState.paginationError) {
        printDesignerState.isPrinting = false;
        appendLog(`分页位置有误：${printDesignerState.paginationError}`);
        return;
    }

    const previewDocument = buildPrintDesignerPreviewDocument(layout, { mode: 'preview' });
    const finalDocument = buildPrintDesignerPreviewDocument(layout, { mode: 'final' });

    const restorePreview = () => {
        frame.srcdoc = previewDocument;
        printDesignerState.isPrinting = false;
        // 清除 onload，防止后续 srcdoc 设置触发 print 死循环
        frame.onload = null;
    };

    // 设置 onload 后，打印完成/失败 恢复预览并清除 onload
    frame.onload = () => {
        try {
            frame.contentWindow.focus();
            frame.contentWindow.print();
        } catch (e) {
            restorePreview();
        }
        window.setTimeout(restorePreview, 300);
    };

    frame.srcdoc = finalDocument;
}

function browserPrintPrintDesigner() {
    printPrintDesignerFinalDocument();
}

function exportPrintDesignerPdf() {
    printPrintDesignerFinalDocument();
}

async function exportPrintDesignerExcel() {
    const layout = calculatePrintLayout();
    if (layout.totalRows <= 0) {
        appendLog('暂无可导出的打印数据');
        return;
    }
    if (layout.paginationMode === 'manual' && printDesignerState.paginationError) {
        appendLog(`分页位置有误：${printDesignerState.paginationError}`);
        return;
    }

    appendLog('正在生成打印布局 Excel...');

    try {
        const response = await fetch('/api/export/print-ready', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                output_name: '打印布局.xlsx',
                layout,
            }),
        });
        const result = await response.json();
        if (response.ok && result.output_path && result.filename) {
            appendLog(`导出 Excel 成功：${result.output_path}`);
            window.location.href = `/api/download?path=${encodeURIComponent(result.filename)}`;
        } else {
            appendLog(`导出 Excel 失败：${result.error || result.message || '未知错误'}`);
        }
    } catch (error) {
        appendLog(`导出 Excel 异常：${error.message}`);
    }
}

function movePrintField(header, targetHeader) {
    if (!header || !targetHeader || header === targetHeader) return;
    const fromIndex = printDesignerState.sourceHeaders.indexOf(header);
    const toIndex = printDesignerState.sourceHeaders.indexOf(targetHeader);
    if (fromIndex < 0 || toIndex < 0) return;
    printDesignerState.sourceHeaders = reorderArrayItem(printDesignerState.sourceHeaders, fromIndex, toIndex);
    printDesignerState.selectedHeaders = printDesignerState.sourceHeaders.filter((item) => printDesignerState.selectedHeaders.includes(item));
    renderPrintDesigner();
}

function bindPrintDesignerEvents() {
    const modal = document.getElementById('printDesignerModal');
    const fieldsList = document.getElementById('printFieldsList');
    const widthsBody = document.getElementById('printWidthsBody');

    if (modal) {
        modal.addEventListener('click', (event) => {
            if (event.target === modal) {
                closePrintDesigner();
            }
        });
    }

    if (fieldsList) {
        fieldsList.addEventListener('dragstart', (event) => {
            const item = event.target.closest('.print-field-item');
            if (!item) return;
            printDesignerState.dragHeader = item.dataset.header || '';
            event.dataTransfer.effectAllowed = 'move';
        });

        fieldsList.addEventListener('dragover', (event) => {
            if (event.target.closest('.print-field-item')) {
                event.preventDefault();
            }
        });

        fieldsList.addEventListener('drop', (event) => {
            const targetItem = event.target.closest('.print-field-item');
            if (!targetItem) return;
            event.preventDefault();
            movePrintField(printDesignerState.dragHeader, targetItem.dataset.header || '');
            printDesignerState.dragHeader = '';
        });

        fieldsList.addEventListener('change', (event) => {
            const checkbox = event.target.closest('input[type="checkbox"]');
            if (!checkbox) return;
            setPrintFieldEnabled(checkbox.dataset.header || '', checkbox.checked);
        });
    }

    if (widthsBody) {
        widthsBody.addEventListener('input', (event) => {
            const input = event.target.closest('.print-width-input');
            if (!input) return;
            updatePrintColumnWidth(input.dataset.header || '', input.value);
        });
    }

 }

// ========== 拖拽上传 ==========

function bindDragAndDrop() {
    const uploadArea = document.getElementById('uploadArea');
    if (!uploadArea) return;

    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('drag-over');
    });

    uploadArea.addEventListener('dragleave', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('drag-over');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('drag-over');
        if (e.dataTransfer.files) {
            handleFileSelect(e.dataTransfer.files);
        }
    });
}

// ========== 文件选择与上传 ==========

function chooseFile() {
    const input = document.getElementById('excelFileInput');
    if (input) {
        input.click();
    }
}

function getFileKey(file) {
    return `${file.name}__${file.size}__${file.lastModified}`;
}

function updateSelectedFilesView() {
    const selectedFileName = document.getElementById('selectedFileName');
    const selectedFilesList = document.getElementById('selectedFilesList');
    const selectedFilesEmpty = document.getElementById('selectedFilesEmpty');
    const selectedFilesCount = document.getElementById('selectedFilesCount');

    if (!selectedFilesList) return;

    if (selectedFilesCount) {
        selectedFilesCount.textContent = `${appState.selectedFiles.length} 个`;
    }

    if (selectedFileName) {
        selectedFileName.textContent = appState.selectedFiles.length > 0
            ? `已添加 ${appState.selectedFiles.length} 个文件`
            : '当前未选择文件';
    }

    if (appState.selectedFiles.length === 0) {
        selectedFilesList.innerHTML = '';
        if (selectedFilesEmpty) {
            selectedFilesList.appendChild(selectedFilesEmpty);
        }
        return;
    }

    selectedFilesList.innerHTML = appState.selectedFiles.map((item) => `
        <div class="selected-file-item selected-file-item--${item.status}">
            <div class="selected-file-meta">
                <div class="selected-file-name">${item.name}</div>
                <div class="selected-file-size">${formatFileSize(item.size)}</div>
            </div>
            <div class="selected-file-status">${item.statusText}</div>
        </div>
    `).join('');
}

function addSelectedFiles(files) {
    const incoming = Array.from(files || [])
        .filter((file) => file.name.endsWith('.xlsx') || file.name.endsWith('.xls'))
        .map((file) => ({
            key: getFileKey(file),
            file,
            name: file.name,
            size: file.size,
            status: 'pending',
            statusText: '待上传',
        }));

    if (incoming.length === 0) {
        appendLog('没有可用的 Excel 文件');
        return [];
    }

    appState.selectedFiles = appState.selectedFiles.concat(incoming);
    updateSelectedFilesView();
    return incoming;
}

async function handleFileSelect(files) {
    if (!files || files.length === 0) return;

    const addedFiles = addSelectedFiles(files);

    for (const item of addedFiles) {
        appendLog(`已添加文件：${item.name} (${formatFileSize(item.size)})`);
    }

    // 自动上传并处理批量文件
    await uploadSelectedFiles(addedFiles);
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

async function uploadFiles(files) {
    const formData = new FormData();
    files.forEach((item) => {
        formData.append('files', item.file);
    });

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        const result = await response.json();
        if (response.ok) {
            appendLog(`批量上传完成：${files.length} 个文件`);
            return { success: true, data: result };
        } else {
            appendLog(`上传失败：${result.error || '未知错误'}`);
            return { success: false, error: result.error };
        }
    } catch (error) {
        appendLog(`上传异常：${error.message}`);
        return { success: false, error: error.message };
    }
}

// ========== 已上传列表 ==========

// 更新已上传计数标题
function updateUploadedCount() {
    const list = document.getElementById('uploadedFilesList');
    const title = list ? list.querySelector('.section-title') : null;
    if (title) {
        const count = list.querySelectorAll('.uploaded-file-item').length;
        title.textContent = `已上传 (${count})`;
    }
}

function appendUploadedFile(name, size) {
    const list = document.getElementById('uploadedFilesList');
    const empty = document.getElementById('uploadedFilesEmpty');
    if (!list) return;

    // 检测重复文件名（忽略大小写）
    const existingItems = list.querySelectorAll('.uploaded-file-name');
    for (let i = 0; i < existingItems.length; i++) {
        if (existingItems[i].textContent.toLowerCase() === name.toLowerCase()) {
            appendLog(`文件 ${name} 已存在，跳过重复添加`);
            return;
        }
    }

    if (empty && empty.parentElement) {
        empty.parentElement.removeChild(empty);
    }

    const item = document.createElement('div');
    item.className = 'uploaded-file-item';
    item.innerHTML = `
        <div class="uploaded-file-meta">
            <span class="uploaded-file-icon">✅</span>
            <span class="uploaded-file-name">${name}</span>
            <span class="uploaded-file-size">${formatFileSize(size)}</span>
        </div>
        <span class="uploaded-file-status">已上传</span>
    `;

    // 保持列表排序：新的在前面
    if (list.firstChild && list.firstChild.tagName === 'DIV') {
        // 如果有子元素且是列表项（不是section-title），插入第一个
        list.insertBefore(item, list.firstChild.nextSibling);
    } else {
        list.appendChild(item);
    }

    // 更新标题计数（通过统一函数）
    updateUploadedCount();
}

async function uploadSelectedFiles(files) {
    if (!files || files.length === 0) return;

    appendLog(`开始上传并处理 ${files.length} 个文件...`);

    files.forEach((item) => {
        item.status = 'uploading';
        item.statusText = '上传中';
    });
    updateSelectedFilesView();

    const result = await uploadFiles(files);
    if (!result.success) {
        files.forEach((item) => {
            item.status = 'error';
            item.statusText = '上传失败';
        });
        updateSelectedFilesView();
        return;
    }

    const results = Array.isArray(result.data.results)
        ? result.data.results
        : result.data.process_result
            ? [result.data]
            : [];

    let successCount = 0;
    const uploadedFiles = [];
    files.forEach((item, index) => {
        const uploadResult = results[index] || result.data;
        const processResult = uploadResult.process_result;
        if (uploadResult && processResult && processResult.status === 'success') {
            item.status = 'success';
            item.statusText = `完成 · ${processResult.total} 条`;
            appendLog(`✓ ${item.name} 处理完成，共 ${processResult.total} 条数据`);
            successCount++;
            uploadedFiles.push({
                name: item.name,
                size: item.size,
            });
        } else {
            item.status = 'error';
            item.statusText = '处理失败';
            appendLog(`✗ ${item.name} 处理失败`);
        }
    });

    updateSelectedFilesView();
    appendLog(`处理完成：${successCount}/${files.length} 成功`);

    // 将成功上传的文件添加到已上传列表（绿色显示）
    uploadedFiles.forEach((file) => {
        appendUploadedFile(file.name, file.size);
    });

    // 初始化标题计数
    updateUploadedCount();

    // 加载最新数据
    await loadCurrentData();
}

// ========== 数据加载与渲染 ==========

async function loadCurrentData() {
    try {
        const response = await fetch('/api/stats');
        const result = await response.json();
        if (result.status === 'success') {
            appendLog(`当前数据：${result.person_count} 人`);
            if (result.headers && result.persons) {
                renderDataTable(result.persons, result.headers);
                syncPrintDesignerStateToCurrentData();
                if (printDesignerState.isOpen) {
                    renderPrintDesigner();
                }
            }
        } else {
            renderEmptyDataTable();
            if (printDesignerState.isOpen) {
                closePrintDesigner();
            }
        }
    } catch (error) {
        appendLog(`加载数据失败：${error.message}`);
    }
}

function renderEmptyDataTable() {
    const tableHead = document.getElementById('tableHead');
    const tableBody = document.getElementById('tableBody');
    const tableEmpty = document.getElementById('tableEmpty');
    const tableInfo = document.getElementById('tableInfo');

    if (tableHead) tableHead.innerHTML = '';
    if (tableBody) tableBody.innerHTML = '';
    if (tableEmpty) tableEmpty.classList.add('is-visible');
    if (tableInfo) tableInfo.textContent = '共 0 行';
}

function renderDataTable(data, headers) {
    const tableHead = document.getElementById('tableHead');
    const tableBody = document.getElementById('tableBody');
    const tableEmpty = document.getElementById('tableEmpty');
    const tableInfo = document.getElementById('tableInfo');

    if (!tableHead || !tableBody) return;

    appState.headers = headers;
    appState.currentData = data;

    // 更新表头（带删除按钮）
    tableHead.innerHTML = `
        <tr>
            ${headers.map((h, i) => `
                <th data-col-index="${i}" data-col-name="${h}">
                    <div class="col-header">
                        <span>${h}</span>
                        <button class="col-delete-btn" data-col-index="${i}" data-col-name="${h}" title="删除列">✖</button>
                    </div>
                </th>
            `).join('')}
            <th class="add-col-btn" data-col-name="new" title="添加列">+</th>
        </tr>
    `;

    // 更新数据行（只渲染前 100 行，避免页面卡顿）
    const displayData = data.slice(0, 100);
    tableBody.innerHTML = displayData.map((row, i) => {
        const isNewRow = row._is_blank;
        // 只渲染第一列带删除按钮，其他列只渲染数据，避免重复
        return `
            <tr class="${isNewRow ? 'add-row-tr' : ''}" data-row-index="${i}">
                <td style="padding-left:24px;min-width:200px;">
                    <span class="editable-cell" contenteditable="true" data-row-index="${i}" data-col-name="${headers[0]}">${row[headers[0]] || ''}</span>
                    <button class="row-delete-btn" data-row-index="${i}" title="删除行">✖</button>
                </td>
                ${headers.slice(1).map((h) => `
                    <td>
                        <span class="editable-cell" contenteditable="true" data-row-index="${i}" data-col-name="${h}">${row[h] || ''}</span>
                    </td>
                `).join('')}
            </tr>
        `;
    }).join('');

    if (data.length > 100) {
        tableBody.innerHTML += `
            <tr>
                <td colspan="${headers.length + 1}" style="text-align:center;color:var(--subtle);">
                    仅显示前 100 行，共 ${data.length} 行数据
                </td>
            </tr>
        `;
    }

    if (tableEmpty) {
        tableEmpty.classList.remove('is-visible');
    }
    tableInfo.textContent = `共 ${data.length} 行`;

    // ========== 事件委托：处理所有行内操作（每次刷新后重新绑定） ==========
    const table = tableBody.closest('.data-table-wrap').querySelector('.data-table');
    let deleting = false;

    // 删除行
    tableBody.addEventListener('click', (e) => {
        if (deleting) return;
        const btn = e.target.closest('.row-delete-btn');
        if (btn) {
            const rowIndex = parseInt(btn.dataset.rowIndex);
            if (isNaN(rowIndex)) return;
            deleting = true;
            appendLog(`正在删除第 ${rowIndex + 1} 行...`);
            fetch('/api/apply/edit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ action: 'delete_rows', row_indices: [rowIndex] })
            }).then(async (res) => {
                const result = await res.json();
                if (result.status === 'success') {
                    appendLog(`已删除第 ${rowIndex + 1} 行`);
                    await loadCurrentData();
                } else {
                    appendLog(`删除失败：${result.error || result.message}`);
                    deleting = false;
                }
            }).catch(err => {
                appendLog(`删除异常：${err.message}`);
                deleting = false;
            });
        }
    });

    // 删除列（在表头绑定）
    tableHead.addEventListener('click', (e) => {
        const btn = e.target.closest('.col-delete-btn');
        if (btn) {
            const colName = btn.dataset.colName;
            appendLog(`正在删除列 ${colName}...`);
            fetch('/api/apply/edit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ action: 'delete_columns', columns: [colName] })
            }).then(async (res) => {
                const result = await res.json();
                if (result.status === 'success') {
                    appendLog(`已删除列 ${colName}`);
                    await loadCurrentData();
                } else {
                    appendLog(`删除失败：${result.error || result.message}`);
                }
            }).catch(err => {
                appendLog(`删除异常：${err.message}`);
            });
        }
        // 添加列
        const addBtn = e.target.closest('.add-col-btn');
        if (addBtn) {
            appendLog('正在添加新列...');
            fetch('/api/apply/edit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ action: 'add_column' })
            }).then(async (res) => {
                const result = await res.json();
                if (result.status === 'success') {
                    appendLog('已添加新列');
                    await loadCurrentData();
                } else {
                    appendLog(`添加失败：${result.error || result.message}`);
                }
            }).catch(err => {
                appendLog(`添加异常：${err.message}`);
            });
        }
    });

    // 单元格编辑保存
    tableBody.addEventListener('input', (e) => {
        const cell = e.target;
        if (!cell.classList.contains('editable-cell')) return;

        const rowIndex = parseInt(cell.dataset.rowIndex);
        const colName = cell.dataset.colName;
        const newValue = cell.textContent.trim();

        if (isNaN(rowIndex) || !colName) return;
        clearTimeout(cell.saveTimer);
        cell.saveTimer = setTimeout(async () => {
            fetch('/api/apply/edit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    action: 'edit_cell',
                    row_index: rowIndex,
                    col_name: colName,
                    value: newValue
                })
            }).then(async (res) => {
                const result = await res.json();
                if (result.status === 'success') {
                    // 更新本地状态
                    if (appState.currentData[rowIndex]) {
                        appState.currentData[rowIndex][colName] = newValue;
                    }
                } else {
                    appendLog(`保存失败：${result.error || result.message}`);
                }
            }).catch(err => {
                appendLog(`保存异常：${err.message}`);
            });
        }, 500);
    });

    // 表头直接编辑（双击列名即可重命名，不需要弹窗）
    tableHead.addEventListener('dblclick', (e) => {
        const span = e.target.closest('.col-header span');
        if (!span) return;
        const th = span.closest('th');
        const currentName = th.dataset.colName;
        if (!currentName) return;

        // 创建 inline 编辑输入框
        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'col-rename-input';
        input.value = currentName;
        input.style.cssText = `
            font-size: inherit;
            font-weight: 600;
            padding: 6px 10px;
            border: 2px solid var(--primary);
            border-radius: 6px;
            outline: none;
            background: #FFFFFF;
            color: var(--text);
            min-width: 60px;
        `;

        const oldSpan = span;
        span.replaceWith(input);
        input.focus();
        input.select();

        const finishRename = () => {
            const newName = input.value.trim();
            if (newName && newName !== currentName) {
                appendLog(`正在重命名 ${currentName} -> ${newName}...`);
                fetch('/api/apply/edit', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        action: 'rename_column',
                        old_name: currentName,
                        new_name: newName
                    })
                }).then(async (res) => {
                    const result = await res.json();
                    if (result.status === 'success') {
                        appendLog(`列名已更改为 ${newName}`);
                        await loadCurrentData();
                    } else {
                        appendLog(`重命名失败：${result.error || result.message}`);
                    }
                }).catch(err => {
                    appendLog(`重命名异常：${err.message}`);
                });
            }
            // 恢复原 span
            span.textContent = currentName;
            span.replaceWith(oldSpan);
        };

        input.addEventListener('blur', finishRename);
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') finishRename();
            if (e.key === 'Escape') {
                input.value = currentName;
                input.blur();
            }
        });
    });
}

// ========== 下载全部数据 ==========

async function downloadAllData() {
    if (appState.currentData.length === 0) {
        appendLog('暂无数据，请先上传 Excel 文件');
        return;
    }

    appendLog(`正在导出 ${appState.currentData.length} 条数据...`);

    try {
        const response = await fetch('/api/export', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                output_name: '全部数据.xlsx'
            })
        });
        const result = await response.json();
        if (result.output_path && result.filename) {
            appendLog(`导出成功：${result.output_path}`);
            // 触发浏览器下载（只传文件名，避免安全校验失败）
            window.location.href = `/api/download?path=${encodeURIComponent(result.filename)}`;
        } else {
            appendLog(`导出失败：${result.error || result.message}`);
        }
    } catch (error) {
        appendLog(`导出异常：${error.message}`);
    }
}

// ========== 日志 ==========

const LOG_LEVEL_CLASS = {
    SYSTEM: 'log-system',
    SUCCESS: 'log-success',
    ACTION: 'log-action',
    WARNING: 'log-warning',
    ERROR: 'log-error',
};

function appendLog(message, level) {
    const logList = document.getElementById('logList');
    const viewport = document.getElementById('logViewport');
    if (!logList || !viewport) return;

    const line = document.createElement('div');
    line.className = 'log-line ' + (LOG_LEVEL_CLASS[level] || 'log-system');
    line.textContent = message;
    logList.appendChild(line);
    viewport.scrollTop = viewport.scrollHeight;
}

// 定期从服务器拉取日志并显示
function startLogPolling() {
    let lastCount = 0;
    setInterval(async () => {
        try {
            const res = await fetch('/api/log?lines=200');
            const data = await res.json();
            const msgs = data.messages || [];
            if (msgs.length > lastCount) {
                const newMsgs = msgs.slice(lastCount);
                for (const m of newMsgs) {
                    appendLog(m.message, m.level);
                }
                lastCount = msgs.length;
            }
        } catch (e) {
            // 忽略拉取错误
        }
    }, 3000);
}

// ========== 菜单事件 ==========

function bindMenuEvents() {
    const menuItems = document.querySelectorAll('.menu-item');
    const homeWorkspace = document.getElementById('homeWorkspace');
    
    menuItems.forEach((item) => {
        item.addEventListener('click', () => {
            menuItems.forEach((menuItem) => menuItem.classList.remove('active'));
            item.classList.add('active');
            const key = item.dataset.menu || '';
            if (key === 'file-organize') {
                appendLog('已切换至 文档导入模块。');
                homeWorkspace.style.display = 'block';
                return;
            }
            // 其他功能菜单暂时未开放
            appendLog(`${item.textContent.trim()} 功能当前不可用。`);
        });
    });
}

// ========== 上传事件绑定 ==========

function bindUploadEvents() {
    const input = document.getElementById('excelFileInput');
    if (!input) return;

    input.addEventListener('change', () => {
        handleFileSelect(input.files);
        input.value = '';  // 重置以允许重复选择同一文件
    });
}

function startProcess() {
    const pendingFiles = appState.selectedFiles.filter((item) => item.status === 'pending' || item.status === 'error');
    if (pendingFiles.length === 0) {
        appendLog('请先添加 Excel 文件');
        return;
    }

    uploadSelectedFiles(pendingFiles);
}

async function clearAllData() {
    appendLog('正在清除所有数据...');

    try {
        const response = await fetch('/api/clear', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
        });
        const result = await response.json();
        if (result.status === 'success') {
            appendLog(`清除成功：${result.message}`);
            // 清空已添加文件列表
            appState.selectedFiles = [];
            updateSelectedFilesView();
            if (printDesignerState.isOpen) {
                closePrintDesigner();
            }
            // 清空 Excel 表格
            renderEmptyDataTable();
            // 清空已上传列表
            const uploadedList = document.getElementById('uploadedFilesList');
            if (uploadedList) {
                uploadedList.innerHTML = '';
                const empty = document.createElement('div');
                empty.className = 'uploaded-files-empty';
                empty.id = 'uploadedFilesEmpty';
                empty.textContent = '暂无已上传文件';
                uploadedList.appendChild(empty);
                updateUploadedCount();
            }
        } else {
            appendLog(`清除失败：${result.message || '未知错误'}`);
        }
    } catch (error) {
        appendLog(`清除异常：${error.message}`);
    }
}

// ========== 模态框 ==========

function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.add('active');
        modal.setAttribute('aria-hidden', 'false');
    }
}

function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.remove('active');
        modal.setAttribute('aria-hidden', 'true');
    }
}

function showDeleteRowDialog() {
    if (appState.currentData.length === 0) {
        appendLog('暂无数据，请先上传文件');
        return;
    }
    document.getElementById('deleteRowInput').value = '';
    openModal('deleteRowModal');
}

function showDeleteColumnDialog() {
    if (appState.currentData.length === 0) {
        appendLog('暂无数据，请先上传文件');
        return;
    }
    document.getElementById('deleteColumnInput').value = '';
    openModal('deleteColumnModal');
}

function showSortDialog() {
    if (appState.currentData.length === 0) {
        appendLog('暂无数据，请先上传文件');
        return;
    }
    const select = document.getElementById('sortColumnSelect');
    select.innerHTML = appState.headers.map(h => `<option value="${h}">${h}</option>`).join('');
    document.getElementById('sortDirection').value = 'true';
    openModal('sortModal');
}

function showFilterDialog() {
    if (appState.currentData.length === 0) {
        appendLog('暂无数据，请先上传文件');
        return;
    }
    const select = document.getElementById('filterColumnSelect');
    select.innerHTML = appState.headers.map(h => `<option value="${h}">${h}</option>`).join('');
    document.getElementById('filterType').value = 'contains';
    document.getElementById('filterValueInput').value = '';
    openModal('filterModal');
}

// ========== 数据处理操作 ==========

async function applyDeleteRow() {
    const input = document.getElementById('deleteRowInput');
    const rowStr = input.value.trim();
    if (!rowStr) {
        appendLog('请输入行索引');
        return;
    }
    const indices = rowStr.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n) && n >= 0);
    if (indices.length === 0) {
        appendLog('请输入有效的行索引');
        return;
    }
    appendLog(`正在删除 ${indices.length} 行...`);
    closeModal('deleteRowModal');
    await applyDataEdit('delete_rows', { row_indices: indices });
}

async function applyDeleteColumn() {
    const input = document.getElementById('deleteColumnInput');
    const colStr = input.value.trim();
    if (!colStr) {
        appendLog('请输入列名');
        return;
    }
    const columns = colStr.split(',').map(s => s.trim()).filter(s => s.length > 0);
    if (columns.length === 0) {
        appendLog('请输入有效的列名');
        return;
    }
    appendLog(`正在删除 ${columns.length} 列...`);
    closeModal('deleteColumnModal');
    await applyDataEdit('delete_columns', { columns });
}

async function applySort() {
    const select = document.getElementById('sortColumnSelect');
    const direction = document.getElementById('sortDirection').value === 'true';
    const sortColumn = select.value;
    if (!sortColumn) {
        appendLog('请选择排序列');
        return;
    }
    appendLog(`正在按 ${sortColumn} ${direction ? '升序' : '降序'}排序...`);
    closeModal('sortModal');
    await applyDataEdit('sort', { sort_column: sortColumn, ascending: direction });
}

async function applyFilter() {
    const select = document.getElementById('filterColumnSelect');
    const type = document.getElementById('filterType').value;
    const value = document.getElementById('filterValueInput').value.trim();
    const filterColumn = select.value;
    if (!filterColumn || !value) {
        appendLog('请填写完整筛选条件');
        return;
    }
    appendLog(`正在筛选 "${filterColumn}" ${type} "${value}"...`);
    closeModal('filterModal');
    await applyDataEdit('filter', { filter_column: filterColumn, filter_value: value, filter_type: type });
}

async function applyDataEdit(action, params) {
    try {
        const response = await fetch('/api/apply/edit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action, ...params })
        });
        const result = await response.json();
        if (result.status === 'success') {
            appendLog(`操作完成：${result.message}`);
            // 重新加载数据
            await loadCurrentData();
        } else {
            appendLog(`操作失败：${result.error || result.message}`);
        }
    } catch (error) {
        appendLog(`操作异常：${error.message}`);
    }
}

// ========== 初始化 ==========

window.chooseFile = chooseFile;
window.downloadAllData = downloadAllData;
window.appendLog = appendLog;
window.startProcess = startProcess;
window.closeModal = closeModal;
window.openPrintDesigner = openPrintDesigner;
window.closePrintDesigner = closePrintDesigner;
window.setPrintPaperSize = setPrintPaperSize;
window.setPrintOrientation = setPrintOrientation;
window.setPrintMargin = setPrintMargin;

window.setPrintTextAlign = setPrintTextAlign;
window.setPrintPaginationMode = setPrintPaginationMode;
window.setPrintPageBreakInput = setPrintPageBreakInput;
window.addPrintPageBreakInput = addPrintPageBreakInput;
window.removePrintPageBreakInput = removePrintPageBreakInput;
window.selectAllPrintFields = selectAllPrintFields;
window.clearAllPrintFields = clearAllPrintFields;
window.autoCalcPrintWidths = autoCalcPrintWidths;
window.averagePrintWidths = averagePrintWidths;
window.restoreDefaultPrintWidths = restoreDefaultPrintWidths;
window.refreshPrintDesignerPreview = refreshPrintDesignerPreview;
window.goToPrintPreviewPage = goToPrintPreviewPage;
window.exportPrintDesignerExcel = exportPrintDesignerExcel;
window.exportPrintDesignerPdf = exportPrintDesignerPdf;
window.browserPrintPrintDesigner = browserPrintPrintDesigner;

window.addEventListener('DOMContentLoaded', () => {
    bindMenuEvents();
    bindUploadEvents();
    bindDragAndDrop();
    bindPrintDesignerEvents();
    updateSelectedFilesView();
    loadCurrentData();
    startLogPolling();

    const viewport = document.getElementById('logViewport');
    if (viewport) {
        viewport.scrollTop = viewport.scrollHeight;
    }
});
