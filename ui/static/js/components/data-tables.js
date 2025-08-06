/**
 * Enhanced Data Tables Component
 * Sortable columns, advanced filtering, pagination, row selection, and bulk actions
 */

class DataTableManager {
  constructor() {
    this.tables = new Map();
    this.sortState = new Map();
    this.filterState = new Map();
    this.selectionState = new Map();
    this.init();
  }

  init() {
    this.setupDataTables();
    this.addDataTableStyles();
  }

  setupDataTables() {
    const tables = document.querySelectorAll('.data-table, table[data-sortable], table[data-filterable]');
    
    tables.forEach(table => {
      this.enhanceTable(table);
    });

    // Auto-enhance tables in specific containers
    this.autoEnhanceTables();
  }

  enhanceTable(table) {
    if (table.classList.contains('data-table-enhanced')) return;

    const tableId = table.id || 'table-' + Date.now();
    table.id = tableId;
    table.classList.add('data-table-enhanced');

    // Initialize table state
    const tableData = {
      id: tableId,
      sortable: table.hasAttribute('data-sortable') || table.classList.contains('sortable'),
      filterable: table.hasAttribute('data-filterable') || table.classList.contains('filterable'),
      selectable: table.hasAttribute('data-selectable') || table.classList.contains('selectable'),
      exportable: table.hasAttribute('data-exportable') || table.classList.contains('exportable'),
      pagination: table.hasAttribute('data-pagination') || table.classList.contains('paginated'),
      pageSize: parseInt(table.getAttribute('data-page-size')) || 10,
      currentPage: 1,
      originalRows: [],
      filteredRows: [],
      selectedRows: new Set()
    };

    this.tables.set(table, tableData);
    this.sortState.set(tableId, { column: null, direction: 'asc' });
    this.filterState.set(tableId, { filters: new Map(), searchTerm: '' });
    this.selectionState.set(tableId, new Set());

    // Store original rows
    const rows = Array.from(table.querySelectorAll('tbody tr'));
    tableData.originalRows = rows.map(row => ({
      element: row,
      data: this.extractRowData(row),
      visible: true
    }));
    tableData.filteredRows = [...tableData.originalRows];

    // Enhance table features
    this.createTableWrapper(table);
    if (tableData.sortable) this.makeSortable(table);
    if (tableData.filterable) this.makeFilterable(table);
    if (tableData.selectable) this.makeSelectable(table);
    if (tableData.pagination) this.addPagination(table);
    if (tableData.exportable) this.addExportButtons(table);

    this.addTableControls(table);
    this.updateTableDisplay(table);
  }

  createTableWrapper(table) {
    if (table.parentNode.classList.contains('data-table-wrapper')) return;

    const wrapper = document.createElement('div');
    wrapper.className = 'data-table-wrapper';
    
    const container = document.createElement('div');
    container.className = 'data-table-container';
    
    table.parentNode.insertBefore(wrapper, table);
    wrapper.appendChild(container);
    container.appendChild(table);
  }

  makeSortable(table) {
    const headers = table.querySelectorAll('thead th');
    
    headers.forEach((header, index) => {
      if (header.hasAttribute('data-no-sort')) return;

      header.classList.add('sortable-header');
      header.setAttribute('role', 'button');
      header.setAttribute('tabindex', '0');
      header.setAttribute('aria-label', `Sort by ${header.textContent.trim()}`);
      
      // Add sort indicator
      const indicator = document.createElement('span');
      indicator.className = 'sort-indicator';
      indicator.innerHTML = '<i class="fas fa-sort"></i>';
      header.appendChild(indicator);

      // Add click handler
      header.addEventListener('click', () => {
        this.sortTable(table, index, header);
      });

      // Add keyboard handler
      header.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          this.sortTable(table, index, header);
        }
      });
    });
  }

  sortTable(table, columnIndex, header) {
    const tableId = table.id;
    const currentSort = this.sortState.get(tableId);
    const tableData = this.tables.get(table);
    
    // Determine sort direction
    let direction = 'asc';
    if (currentSort.column === columnIndex && currentSort.direction === 'asc') {
      direction = 'desc';
    }

    // Update sort state
    this.sortState.set(tableId, { column: columnIndex, direction });

    // Update visual indicators
    this.updateSortIndicators(table, columnIndex, direction);

    // Sort the data
    const sortedRows = this.sortRows(tableData.filteredRows, columnIndex, direction);
    tableData.filteredRows = sortedRows;

    // Update display
    this.updateTableDisplay(table);
    
    // Announce to screen readers
    this.announceSortChange(header.textContent.trim(), direction);
  }

  sortRows(rows, columnIndex, direction) {
    return rows.sort((a, b) => {
      const aValue = this.getCellValue(a.element, columnIndex);
      const bValue = this.getCellValue(b.element, columnIndex);
      
      // Try numeric comparison first
      const aNum = parseFloat(aValue);
      const bNum = parseFloat(bValue);
      
      let comparison = 0;
      
      if (!isNaN(aNum) && !isNaN(bNum)) {
        comparison = aNum - bNum;
      } else {
        // String comparison
        comparison = aValue.toLowerCase().localeCompare(bValue.toLowerCase());
      }
      
      return direction === 'asc' ? comparison : -comparison;
    });
  }

  getCellValue(row, columnIndex) {
    const cell = row.cells[columnIndex];
    if (!cell) return '';
    
    // Check for data-sort-value attribute first
    const sortValue = cell.getAttribute('data-sort-value');
    if (sortValue !== null) return sortValue;
    
    // Otherwise use text content
    return cell.textContent.trim();
  }

  updateSortIndicators(table, activeColumn, direction) {
    const headers = table.querySelectorAll('thead th .sort-indicator');
    
    headers.forEach((indicator, index) => {
      const icon = indicator.querySelector('i');
      
      if (index === activeColumn) {
        icon.className = direction === 'asc' ? 'fas fa-sort-up' : 'fas fa-sort-down';
        indicator.parentNode.setAttribute('aria-label', 
          `Sorted by ${indicator.parentNode.textContent.trim()} ${direction}ending`);
      } else {
        icon.className = 'fas fa-sort';
      }
    });
  }

  makeFilterable(table) {
    const wrapper = table.closest('.data-table-wrapper');
    if (!wrapper) return;

    // Create filter bar
    const filterBar = document.createElement('div');
    filterBar.className = 'data-table-filters mb-3';
    
    // Global search
    const searchGroup = document.createElement('div');
    searchGroup.className = 'input-group mb-2';
    searchGroup.innerHTML = `
      <span class="input-group-text"><i class="fas fa-search"></i></span>
      <input type="text" class="form-control" placeholder="Search all columns..." id="${table.id}-global-search">
      <button class="btn btn-outline-secondary" type="button" id="${table.id}-clear-search">
        <i class="fas fa-times"></i>
      </button>
    `;
    
    filterBar.appendChild(searchGroup);

    // Column filters
    const columnFilters = document.createElement('div');
    columnFilters.className = 'row g-2';
    
    const headers = table.querySelectorAll('thead th');
    headers.forEach((header, index) => {
      if (header.hasAttribute('data-no-filter')) return;

      const filterType = header.getAttribute('data-filter-type') || 'text';
      const filterCol = document.createElement('div');
      filterCol.className = 'col-md-3';
      
      let filterInput = '';
      const columnName = header.textContent.trim();
      
      switch (filterType) {
        case 'select':
          const options = this.getUniqueColumnValues(table, index);
          filterInput = `
            <select class="form-select column-filter" data-column="${index}">
              <option value="">All ${columnName}</option>
              ${options.map(opt => `<option value="${opt}">${opt}</option>`).join('')}
            </select>
          `;
          break;
        case 'date':
          filterInput = `
            <input type="date" class="form-control column-filter" data-column="${index}" placeholder="Filter by ${columnName}">
          `;
          break;
        case 'number':
          filterInput = `
            <input type="number" class="form-control column-filter" data-column="${index}" placeholder="Filter by ${columnName}">
          `;
          break;
        default:
          filterInput = `
            <input type="text" class="form-control column-filter" data-column="${index}" placeholder="Filter by ${columnName}">
          `;
      }
      
      filterCol.innerHTML = filterInput;
      columnFilters.appendChild(filterCol);
    });
    
    if (columnFilters.children.length > 0) {
      filterBar.appendChild(columnFilters);
    }

    // Insert filter bar
    wrapper.insertBefore(filterBar, wrapper.firstChild);

    // Setup filter handlers
    this.setupFilterHandlers(table);
  }

  getUniqueColumnValues(table, columnIndex) {
    const values = new Set();
    const rows = table.querySelectorAll('tbody tr');
    
    rows.forEach(row => {
      const cell = row.cells[columnIndex];
      if (cell) {
        const value = cell.textContent.trim();
        if (value) values.add(value);
      }
    });
    
    return Array.from(values).sort();
  }

  setupFilterHandlers(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const globalSearch = wrapper.querySelector(`#${table.id}-global-search`);
    const clearButton = wrapper.querySelector(`#${table.id}-clear-search`);
    const columnFilters = wrapper.querySelectorAll('.column-filter');

    // Global search
    if (globalSearch) {
      let searchTimeout;
      globalSearch.addEventListener('input', (e) => {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
          this.applyGlobalSearch(table, e.target.value);
        }, 300);
      });
    }

    // Clear search
    if (clearButton) {
      clearButton.addEventListener('click', () => {
        if (globalSearch) {
          globalSearch.value = '';
          this.applyGlobalSearch(table, '');
        }
      });
    }

    // Column filters
    columnFilters.forEach(filter => {
      let filterTimeout;
      filter.addEventListener('input', (e) => {
        clearTimeout(filterTimeout);
        filterTimeout = setTimeout(() => {
          this.applyColumnFilter(table, parseInt(e.target.getAttribute('data-column')), e.target.value);
        }, 300);
      });
    });
  }

  applyGlobalSearch(table, searchTerm) {
    const tableId = table.id;
    const filterState = this.filterState.get(tableId);
    const tableData = this.tables.get(table);
    
    filterState.searchTerm = searchTerm.toLowerCase();
    
    // Apply all filters
    this.applyAllFilters(table);
  }

  applyColumnFilter(table, columnIndex, filterValue) {
    const tableId = table.id;
    const filterState = this.filterState.get(tableId);
    
    if (filterValue) {
      filterState.filters.set(columnIndex, filterValue.toLowerCase());
    } else {
      filterState.filters.delete(columnIndex);
    }
    
    // Apply all filters
    this.applyAllFilters(table);
  }

  applyAllFilters(table) {
    const tableId = table.id;
    const filterState = this.filterState.get(tableId);
    const tableData = this.tables.get(table);
    
    // Filter rows
    tableData.filteredRows = tableData.originalRows.filter(rowData => {
      const row = rowData.element;
      
      // Global search filter
      if (filterState.searchTerm) {
        const rowText = row.textContent.toLowerCase();
        if (!rowText.includes(filterState.searchTerm)) {
          return false;
        }
      }
      
      // Column filters
      for (const [columnIndex, filterValue] of filterState.filters) {
        const cellValue = this.getCellValue(row, columnIndex).toLowerCase();
        if (!cellValue.includes(filterValue)) {
          return false;
        }
      }
      
      return true;
    });
    
    // Reset to first page
    tableData.currentPage = 1;
    
    // Update display
    this.updateTableDisplay(table);
    this.updateFilterStatus(table);
  }

  updateFilterStatus(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const tableData = this.tables.get(table);
    
    let statusElement = wrapper.querySelector('.filter-status');
    if (!statusElement) {
      statusElement = document.createElement('div');
      statusElement.className = 'filter-status text-muted small mb-2';
      const filtersDiv = wrapper.querySelector('.data-table-filters');
      filtersDiv.appendChild(statusElement);
    }
    
    const total = tableData.originalRows.length;
    const filtered = tableData.filteredRows.length;
    
    if (filtered !== total) {
      statusElement.textContent = `Showing ${filtered} of ${total} records`;
      statusElement.style.display = 'block';
    } else {
      statusElement.style.display = 'none';
    }
  }

  makeSelectable(table) {
    const tableData = this.tables.get(table);
    
    // Add select all checkbox to header
    const thead = table.querySelector('thead tr');
    if (thead && !thead.querySelector('.select-all-cell')) {
      const selectAllCell = document.createElement('th');
      selectAllCell.className = 'select-all-cell';
      selectAllCell.innerHTML = `
        <div class="form-check">
          <input class="form-check-input select-all" type="checkbox" id="${table.id}-select-all">
          <label class="form-check-label" for="${table.id}-select-all">
            <span class="visually-hidden">Select all rows</span>
          </label>
        </div>
      `;
      thead.insertBefore(selectAllCell, thead.firstChild);
    }

    // Add checkboxes to rows
    const rows = table.querySelectorAll('tbody tr');
    rows.forEach((row, index) => {
      if (!row.querySelector('.select-cell')) {
        const selectCell = document.createElement('td');
        selectCell.className = 'select-cell';
        selectCell.innerHTML = `
          <div class="form-check">
            <input class="form-check-input row-select" type="checkbox" data-row-index="${index}">
            <label class="form-check-label">
              <span class="visually-hidden">Select row</span>
            </label>
          </div>
        `;
        row.insertBefore(selectCell, row.firstChild);
      }
    });

    // Setup selection handlers
    this.setupSelectionHandlers(table);
  }

  setupSelectionHandlers(table) {
    const selectAll = table.querySelector('.select-all');
    const rowSelects = table.querySelectorAll('.row-select');
    
    // Select all handler
    if (selectAll) {
      selectAll.addEventListener('change', (e) => {
        this.toggleAllRows(table, e.target.checked);
      });
    }

    // Individual row handlers
    rowSelects.forEach(checkbox => {
      checkbox.addEventListener('change', (e) => {
        this.toggleRow(table, parseInt(e.target.getAttribute('data-row-index')), e.target.checked);
      });
    });

    // Add bulk actions
    this.createBulkActions(table);
  }

  toggleAllRows(table, selected) {
    const tableId = table.id;
    const selectionState = this.selectionState.get(tableId);
    const rowSelects = table.querySelectorAll('.row-select');
    
    rowSelects.forEach((checkbox, index) => {
      checkbox.checked = selected;
      if (selected) {
        selectionState.add(index);
      } else {
        selectionState.delete(index);
      }
    });

    this.updateBulkActions(table);
  }

  toggleRow(table, rowIndex, selected) {
    const tableId = table.id;
    const selectionState = this.selectionState.get(tableId);
    
    if (selected) {
      selectionState.add(rowIndex);
    } else {
      selectionState.delete(rowIndex);
    }

    // Update select all checkbox
    const selectAll = table.querySelector('.select-all');
    const totalRows = table.querySelectorAll('.row-select').length;
    
    if (selectAll) {
      selectAll.checked = selectionState.size === totalRows;
      selectAll.indeterminate = selectionState.size > 0 && selectionState.size < totalRows;
    }

    this.updateBulkActions(table);
  }

  createBulkActions(table) {
    const wrapper = table.closest('.data-table-wrapper');
    if (!wrapper || wrapper.querySelector('.bulk-actions')) return;

    const bulkActions = document.createElement('div');
    bulkActions.className = 'bulk-actions mb-3';
    bulkActions.style.display = 'none';
    bulkActions.innerHTML = `
      <div class="d-flex align-items-center gap-2">
        <span class="selected-count">0 selected</span>
        <button class="btn btn-sm btn-primary bulk-action" data-action="export">
          <i class="fas fa-download"></i> Export Selected
        </button>
        <button class="btn btn-sm btn-danger bulk-action" data-action="delete">
          <i class="fas fa-trash"></i> Delete Selected
        </button>
        <button class="btn btn-sm btn-secondary" onclick="window.dataTableManager.clearSelection('${table.id}')">
          <i class="fas fa-times"></i> Clear Selection
        </button>
      </div>
    `;

    const container = wrapper.querySelector('.data-table-container');
    wrapper.insertBefore(bulkActions, container);

    // Setup bulk action handlers
    const actionButtons = bulkActions.querySelectorAll('.bulk-action');
    actionButtons.forEach(button => {
      button.addEventListener('click', (e) => {
        const action = e.currentTarget.getAttribute('data-action');
        this.handleBulkAction(table, action);
      });
    });
  }

  updateBulkActions(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const bulkActions = wrapper.querySelector('.bulk-actions');
    const selectionState = this.selectionState.get(table.id);
    
    if (bulkActions) {
      const selectedCount = selectionState.size;
      const countElement = bulkActions.querySelector('.selected-count');
      
      if (selectedCount > 0) {
        bulkActions.style.display = 'block';
        countElement.textContent = `${selectedCount} selected`;
      } else {
        bulkActions.style.display = 'none';
      }
    }
  }

  handleBulkAction(table, action) {
    const selectionState = this.selectionState.get(table.id);
    const selectedRows = Array.from(selectionState);
    
    if (selectedRows.length === 0) {
      if (window.modernTheme) {
        window.modernTheme.showToast('No rows selected', 'warning');
      }
      return;
    }

    switch (action) {
      case 'export':
        this.exportSelectedRows(table, selectedRows);
        break;
      case 'delete':
        this.deleteSelectedRows(table, selectedRows);
        break;
    }
  }

  exportSelectedRows(table, selectedRows) {
    const rows = table.querySelectorAll('tbody tr');
    const headers = Array.from(table.querySelectorAll('thead th')).map(th => th.textContent.trim());
    
    let csvContent = headers.join(',') + '\n';
    
    selectedRows.forEach(rowIndex => {
      const row = rows[rowIndex];
      if (row) {
        const cells = Array.from(row.cells).slice(1); // Skip checkbox column
        const rowData = cells.map(cell => `"${cell.textContent.trim()}"`);
        csvContent += rowData.join(',') + '\n';
      }
    });

    this.downloadCSV(csvContent, `${table.id}-export.csv`);
  }

  deleteSelectedRows(table, selectedRows) {
    if (window.formManager) {
      window.formManager.showConfirmation(
        `Are you sure you want to delete ${selectedRows.length} selected rows?`,
        () => {
          // Simulate delete operation
          selectedRows.sort((a, b) => b - a); // Delete from bottom to top
          const rows = table.querySelectorAll('tbody tr');
          
          selectedRows.forEach(rowIndex => {
            const row = rows[rowIndex];
            if (row) {
              row.remove();
            }
          });

          // Clear selection
          this.clearSelection(table.id);
          
          if (window.modernTheme) {
            window.modernTheme.showToast(`${selectedRows.length} rows deleted`, 'success');
          }
        },
        { type: 'danger', confirmText: 'Delete', buttonClass: 'btn-danger' }
      );
    }
  }

  addPagination(table) {
    const wrapper = table.closest('.data-table-wrapper');
    if (!wrapper || wrapper.querySelector('.data-table-pagination')) return;

    const pagination = document.createElement('div');
    pagination.className = 'data-table-pagination d-flex justify-content-between align-items-center mt-3';
    pagination.innerHTML = `
      <div class="pagination-info">
        <span class="current-page-info"></span>
      </div>
      <div class="d-flex align-items-center gap-2">
        <label class="form-label mb-0 me-2">Rows per page:</label>
        <select class="form-select form-select-sm page-size-select" style="width: auto;">
          <option value="5">5</option>
          <option value="10" selected>10</option>
          <option value="25">25</option>
          <option value="50">50</option>
          <option value="100">100</option>
        </select>
      </div>
      <nav aria-label="Table pagination">
        <ul class="pagination pagination-sm mb-0">
          <li class="page-item">
            <button class="page-link" data-page="prev" aria-label="Previous page">
              <i class="fas fa-chevron-left"></i>
            </button>
          </li>
          <li class="page-item">
            <button class="page-link" data-page="next" aria-label="Next page">
              <i class="fas fa-chevron-right"></i>
            </button>
          </li>
        </ul>
      </nav>
    `;

    wrapper.appendChild(pagination);

    // Setup pagination handlers
    this.setupPaginationHandlers(table);
  }

  setupPaginationHandlers(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const pageButtons = wrapper.querySelectorAll('[data-page]');
    const pageSizeSelect = wrapper.querySelector('.page-size-select');
    
    // Page navigation
    pageButtons.forEach(button => {
      button.addEventListener('click', (e) => {
        const action = e.currentTarget.getAttribute('data-page');
        if (action === 'prev') {
          this.previousPage(table);
        } else if (action === 'next') {
          this.nextPage(table);
        }
      });
    });

    // Page size change
    if (pageSizeSelect) {
      pageSizeSelect.addEventListener('change', (e) => {
        const tableData = this.tables.get(table);
        tableData.pageSize = parseInt(e.target.value);
        tableData.currentPage = 1;
        this.updateTableDisplay(table);
      });
    }
  }

  previousPage(table) {
    const tableData = this.tables.get(table);
    if (tableData.currentPage > 1) {
      tableData.currentPage--;
      this.updateTableDisplay(table);
    }
  }

  nextPage(table) {
    const tableData = this.tables.get(table);
    const totalPages = Math.ceil(tableData.filteredRows.length / tableData.pageSize);
    
    if (tableData.currentPage < totalPages) {
      tableData.currentPage++;
      this.updateTableDisplay(table);
    }
  }

  updateTableDisplay(table) {
    const tableData = this.tables.get(table);
    const tbody = table.querySelector('tbody');
    
    if (!tbody) return;

    // Clear current display
    tbody.innerHTML = '';

    // Calculate pagination
    const startIndex = (tableData.currentPage - 1) * tableData.pageSize;
    const endIndex = startIndex + tableData.pageSize;
    const pageRows = tableData.pagination ? 
      tableData.filteredRows.slice(startIndex, endIndex) : 
      tableData.filteredRows;

    // Display rows
    pageRows.forEach(rowData => {
      tbody.appendChild(rowData.element);
    });

    // Update pagination info
    this.updatePaginationInfo(table);
  }

  updatePaginationInfo(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const tableData = this.tables.get(table);
    const infoElement = wrapper.querySelector('.current-page-info');
    const prevButton = wrapper.querySelector('[data-page="prev"]');
    const nextButton = wrapper.querySelector('[data-page="next"]');
    
    if (tableData.pagination && infoElement) {
      const total = tableData.filteredRows.length;
      const startIndex = (tableData.currentPage - 1) * tableData.pageSize + 1;
      const endIndex = Math.min(startIndex + tableData.pageSize - 1, total);
      const totalPages = Math.ceil(total / tableData.pageSize);
      
      infoElement.textContent = `Showing ${startIndex}-${endIndex} of ${total} entries (Page ${tableData.currentPage} of ${totalPages})`;
      
      if (prevButton) {
        prevButton.disabled = tableData.currentPage === 1;
      }
      
      if (nextButton) {
        nextButton.disabled = tableData.currentPage === totalPages;
      }
    }
  }

  addExportButtons(table) {
    const wrapper = table.closest('.data-table-wrapper');
    let controls = wrapper.querySelector('.table-controls');
    
    if (!controls) {
      controls = document.createElement('div');
      controls.className = 'table-controls mb-3 d-flex justify-content-end gap-2';
      const container = wrapper.querySelector('.data-table-container');
      wrapper.insertBefore(controls, container);
    }

    const exportGroup = document.createElement('div');
    exportGroup.className = 'btn-group';
    exportGroup.innerHTML = `
      <button class="btn btn-outline-primary btn-sm export-csv">
        <i class="fas fa-file-csv"></i> Export CSV
      </button>
      <button class="btn btn-outline-success btn-sm export-excel">
        <i class="fas fa-file-excel"></i> Export Excel
      </button>
    `;

    controls.appendChild(exportGroup);

    // Setup export handlers
    const csvButton = exportGroup.querySelector('.export-csv');
    const excelButton = exportGroup.querySelector('.export-excel');

    csvButton.addEventListener('click', () => this.exportTableCSV(table));
    excelButton.addEventListener('click', () => this.exportTableExcel(table));
  }

  exportTableCSV(table) {
    const tableData = this.tables.get(table);
    const headers = Array.from(table.querySelectorAll('thead th'))
      .filter(th => !th.classList.contains('select-all-cell'))
      .map(th => th.textContent.trim());
    
    let csvContent = headers.join(',') + '\n';
    
    tableData.filteredRows.forEach(rowData => {
      const row = rowData.element;
      const cells = Array.from(row.cells).filter(cell => !cell.classList.contains('select-cell'));
      const rowData2 = cells.map(cell => `"${cell.textContent.trim()}"`);
      csvContent += rowData2.join(',') + '\n';
    });

    this.downloadCSV(csvContent, `${table.id}-export.csv`);
  }

  exportTableExcel(table) {
    // For demo purposes, export as CSV with .xlsx extension
    // In a real application, you'd use a library like SheetJS
    this.exportTableCSV(table);
    
    if (window.modernTheme) {
      window.modernTheme.showToast('Excel export feature coming soon. CSV exported instead.', 'info');
    }
  }

  downloadCSV(csvContent, filename) {
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    
    if (link.download !== undefined) {
      const url = URL.createObjectURL(blob);
      link.setAttribute('href', url);
      link.setAttribute('download', filename);
      link.style.visibility = 'hidden';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }
  }

  addTableControls(table) {
    const wrapper = table.closest('.data-table-wrapper');
    let controls = wrapper.querySelector('.table-controls');
    
    if (!controls) {
      controls = document.createElement('div');
      controls.className = 'table-controls mb-3 d-flex justify-content-between align-items-center';
      const container = wrapper.querySelector('.data-table-container');
      wrapper.insertBefore(controls, container);
    }

    // Add refresh button
    const refreshButton = document.createElement('button');
    refreshButton.className = 'btn btn-outline-secondary btn-sm';
    refreshButton.innerHTML = '<i class="fas fa-sync-alt"></i> Refresh';
    refreshButton.addEventListener('click', () => this.refreshTable(table));
    
    controls.appendChild(refreshButton);
  }

  refreshTable(table) {
    const tableData = this.tables.get(table);
    
    // Reset filters and sorting
    this.resetFilters(table);
    this.resetSort(table);
    this.clearSelection(table.id);
    
    // Reset pagination
    tableData.currentPage = 1;
    
    // Update display
    this.updateTableDisplay(table);
    
    if (window.modernTheme) {
      window.modernTheme.showToast('Table refreshed', 'success');
    }
  }

  resetFilters(table) {
    const wrapper = table.closest('.data-table-wrapper');
    const filterInputs = wrapper.querySelectorAll('.column-filter, #' + table.id + '-global-search');
    
    filterInputs.forEach(input => {
      input.value = '';
    });

    const filterState = this.filterState.get(table.id);
    filterState.filters.clear();
    filterState.searchTerm = '';

    this.applyAllFilters(table);
  }

  resetSort(table) {
    const sortState = this.sortState.get(table.id);
    sortState.column = null;
    sortState.direction = 'asc';

    // Reset visual indicators
    const indicators = table.querySelectorAll('.sort-indicator i');
    indicators.forEach(icon => {
      icon.className = 'fas fa-sort';
    });

    // Reset data order
    const tableData = this.tables.get(table);
    tableData.filteredRows = [...tableData.originalRows];
    
    this.updateTableDisplay(table);
  }

  clearSelection(tableId) {
    const table = document.getElementById(tableId);
    const selectionState = this.selectionState.get(tableId);
    
    selectionState.clear();
    
    // Clear checkboxes
    const checkboxes = table.querySelectorAll('.row-select, .select-all');
    checkboxes.forEach(checkbox => {
      checkbox.checked = false;
      checkbox.indeterminate = false;
    });

    this.updateBulkActions(table);
  }

  extractRowData(row) {
    const cells = Array.from(row.cells);
    return cells.map(cell => cell.textContent.trim());
  }

  autoEnhanceTables() {
    // Auto-enhance tables in common containers
    const containers = document.querySelectorAll('.table-responsive, .card-body');
    
    containers.forEach(container => {
      const tables = container.querySelectorAll('table:not(.data-table-enhanced)');
      tables.forEach(table => {
        // Add basic enhancements
        table.setAttribute('data-sortable', '');
        table.setAttribute('data-filterable', '');
        table.setAttribute('data-pagination', '');
        this.enhanceTable(table);
      });
    });
  }

  addDataTableStyles() {
    if (document.querySelector('#data-table-styles')) return;

    const style = document.createElement('style');
    style.id = 'data-table-styles';
    style.textContent = `
      .data-table-wrapper {
        background: white;
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-sm);
        overflow: hidden;
      }
      
      .data-table-container {
        overflow-x: auto;
      }
      
      .data-table-enhanced {
        margin: 0;
        width: 100%;
      }
      
      .data-table-enhanced th,
      .data-table-enhanced td {
        padding: 0.75rem;
        border-bottom: 1px solid var(--border-light);
        vertical-align: middle;
      }
      
      .data-table-enhanced thead th {
        background: var(--gray-50);
        font-weight: 600;
        color: var(--text-primary);
        position: sticky;
        top: 0;
        z-index: 10;
      }
      
      .sortable-header {
        cursor: pointer;
        user-select: none;
        position: relative;
        transition: all 0.2s ease;
      }
      
      .sortable-header:hover {
        background: var(--gray-100);
      }
      
      .sortable-header:focus {
        outline: 2px solid var(--primary-500);
        outline-offset: -2px;
      }
      
      .sort-indicator {
        position: absolute;
        right: 0.5rem;
        top: 50%;
        transform: translateY(-50%);
        opacity: 0.5;
        transition: opacity 0.2s ease;
      }
      
      .sortable-header:hover .sort-indicator,
      .sort-indicator:has(.fa-sort-up),
      .sort-indicator:has(.fa-sort-down) {
        opacity: 1;
      }
      
      .data-table-filters {
        padding: 1rem;
        background: var(--gray-50);
        border-bottom: 1px solid var(--border-light);
      }
      
      .table-controls {
        padding: 1rem;
        background: var(--gray-50);
        border-bottom: 1px solid var(--border-light);
      }
      
      .bulk-actions {
        padding: 1rem;
        background: var(--primary-50);
        border: 1px solid var(--primary-200);
        border-radius: var(--radius-md);
        margin: 1rem;
      }
      
      .select-all-cell,
      .select-cell {
        width: 50px;
        text-align: center;
      }
      
      .data-table-pagination {
        padding: 1rem;
        background: var(--gray-50);
        border-top: 1px solid var(--border-light);
      }
      
      .pagination-info {
        font-size: 0.875rem;
        color: var(--text-muted);
      }
      
      .page-size-select {
        width: auto !important;
        min-width: 80px;
      }
      
      .data-table-enhanced tbody tr:hover {
        background: var(--gray-50);
      }
      
      .data-table-enhanced tbody tr.selected {
        background: var(--primary-50);
      }
      
      .filter-status {
        padding: 0.5rem 0;
        font-style: italic;
      }
      
      @media (max-width: 768px) {
        .data-table-wrapper {
          margin: 0 -1rem;
          border-radius: 0;
        }
        
        .data-table-filters .row {
          flex-direction: column;
        }
        
        .data-table-filters .col-md-3 {
          margin-bottom: 0.5rem;
        }
        
        .data-table-pagination {
          flex-direction: column;
          gap: 1rem;
          text-align: center;
        }
        
        .table-controls {
          flex-direction: column;
          gap: 1rem;
        }
      }
    `;
    document.head.appendChild(style);
  }

  // Utility methods
  announceSortChange(columnName, direction) {
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', 'polite');
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = `Table sorted by ${columnName} in ${direction}ending order`;
    document.body.appendChild(announcement);
    
    setTimeout(() => {
      document.body.removeChild(announcement);
    }, 1000);
  }

  // Public API methods
  getSelectedRows(tableId) {
    return Array.from(this.selectionState.get(tableId) || []);
  }

  selectRows(tableId, rowIndices) {
    const table = document.getElementById(tableId);
    if (!table) return;

    rowIndices.forEach(index => {
      this.toggleRow(table, index, true);
    });
  }

  getTableData(tableId) {
    const table = document.getElementById(tableId);
    const tableData = this.tables.get(table);
    
    return {
      totalRows: tableData.originalRows.length,
      filteredRows: tableData.filteredRows.length,
      currentPage: tableData.currentPage,
      pageSize: tableData.pageSize,
      selectedCount: this.selectionState.get(tableId).size
    };
  }

  refreshTableData(tableId, newData) {
    const table = document.getElementById(tableId);
    if (!table || !newData) return;

    // This would typically refresh from server data
    // For demo purposes, we'll just refresh the current data
    this.refreshTable(table);
  }
}

// Initialize data table manager
document.addEventListener('DOMContentLoaded', () => {
  window.dataTableManager = new DataTableManager();
});

// Export for use in other scripts
window.DataTableManager = DataTableManager;