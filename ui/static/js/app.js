/**
 * Main Application Controller
 * Coordinates all interactive components and provides global app functionality
 */

class MultiTenantApp {
  constructor() {
    this.components = {};
    this.config = {
      theme: localStorage.getItem('theme') || 'light',
      sidebarCollapsed: localStorage.getItem('sidebar-collapsed') === 'true',
      animations: !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    };
    this.init();
  }

  init() {
    this.setupGlobalEventHandlers();
    this.initializeComponents();
    this.setupNotificationSystem();
    this.setupErrorHandling();
    this.setupPerformanceMonitoring();
    
    // Mark app as ready
    document.body.classList.add('app-ready');
    this.announceToScreenReader('Application loaded successfully');
  }

  setupGlobalEventHandlers() {
    // Global keyboard shortcuts
    document.addEventListener('keydown', (e) => {
      this.handleGlobalShortcuts(e);
    });

    // Handle network status changes
    window.addEventListener('online', () => {
      this.showNotification('Connection restored', 'success');
    });

    window.addEventListener('offline', () => {
      this.showNotification('Connection lost. Working offline.', 'warning');
    });

    // Handle visibility changes
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') {
        this.handleAppFocus();
      }
    });

    // Handle errors
    window.addEventListener('error', (e) => {
      this.handleGlobalError(e.error);
    });

    window.addEventListener('unhandledrejection', (e) => {
      this.handleGlobalError(e.reason);
    });
  }

  initializeComponents() {
    // Store component references
    this.components = {
      navigation: window.navigationManager,
      dashboard: window.dashboardManager,
      forms: window.formManager,
      dataTables: window.dataTableManager,
      ux: window.uxFeatures,
      theme: window.modernTheme
    };

    // Initialize component integrations
    this.setupComponentIntegrations();
  }

  setupComponentIntegrations() {
    // Integrate form manager with data tables
    if (this.components.forms && this.components.dataTables) {
      this.setupFormTableIntegration();
    }

    // Integrate dashboard with notifications
    if (this.components.dashboard && this.components.theme) {
      this.setupDashboardIntegration();
    }

    // Integrate navigation with shortcuts
    if (this.components.navigation && this.components.ux) {
      this.setupNavigationIntegration();
    }
  }

  setupFormTableIntegration() {
    // Auto-refresh tables after form submissions
    document.addEventListener('submit', (e) => {
      const form = e.target;
      if (form.classList.contains('refresh-tables-on-submit')) {
        setTimeout(() => {
          const tables = document.querySelectorAll('.data-table-enhanced');
          tables.forEach(table => {
            if (this.components.dataTables) {
              this.components.dataTables.refreshTable(table);
            }
          });
        }, 1000);
      }
    });
  }

  setupDashboardIntegration() {
    // Auto-refresh dashboard data periodically
    if (this.isDashboardPage()) {
      setInterval(() => {
        if (document.visibilityState === 'visible') {
          this.refreshDashboardData();
        }
      }, 60000); // Every minute
    }
  }

  setupNavigationIntegration() {
    // Add navigation shortcuts
    if (this.components.ux) {
      this.components.ux.addShortcut('g h', () => this.navigateToHome());
      this.components.ux.addShortcut('g d', () => this.navigateToDashboard());
      this.components.ux.addShortcut('g u', () => this.navigateToUsers());
      this.components.ux.addShortcut('g o', () => this.navigateToOrgs());
    }
  }

  setupNotificationSystem() {
    // Enhanced notification system
    if (!this.components.theme) return;

    // Auto-hide notifications based on type
    const originalShowToast = this.components.theme.showToast.bind(this.components.theme);
    this.components.theme.showToast = (message, type = 'info', duration = null) => {
      const durations = {
        success: 3000,
        info: 5000,
        warning: 7000,
        danger: 10000
      };
      
      const finalDuration = duration || durations[type] || 5000;
      originalShowToast(message, type, finalDuration);
    };
  }

  setupErrorHandling() {
    this.errorCount = 0;
    this.maxErrors = 5;
  }

  setupPerformanceMonitoring() {
    // Monitor performance metrics
    if ('performance' in window && 'PerformanceObserver' in window) {
      this.setupPerformanceObserver();
    }
  }

  setupPerformanceObserver() {
    try {
      const observer = new PerformanceObserver((list) => {
        const entries = list.getEntries();
        entries.forEach(entry => {
          if (entry.entryType === 'largest-contentful-paint') {
            if (entry.startTime > 2500) { // LCP > 2.5s
              console.warn('Large Contentful Paint is slow:', entry.startTime);
            }
          }
          
          if (entry.entryType === 'layout-shift') {
            if (entry.value > 0.1) { // CLS > 0.1
              console.warn('Cumulative Layout Shift detected:', entry.value);
            }
          }
        });
      });

      observer.observe({ entryTypes: ['largest-contentful-paint', 'layout-shift'] });
    } catch (e) {
      console.log('Performance monitoring not available');
    }
  }

  handleGlobalShortcuts(e) {
    // Skip if user is typing
    if (e.target.matches('input, textarea, select, [contenteditable]')) {
      return;
    }

    // Global app shortcuts
    if (e.ctrlKey || e.metaKey) {
      switch (e.key) {
        case '/':
          e.preventDefault();
          this.showShortcutHelp();
          break;
        case 'k':
          e.preventDefault();
          this.showCommandPalette();
          break;
      }
    }

    // Alt shortcuts
    if (e.altKey) {
      switch (e.key) {
        case 't':
          e.preventDefault();
          this.toggleTheme();
          break;
        case 'r':
          e.preventDefault();
          this.refreshCurrentPage();
          break;
      }
    }
  }

  handleAppFocus() {
    // Refresh data when app regains focus
    if (this.isDashboardPage()) {
      this.refreshDashboardData();
    }
    
    // Update timestamps
    this.updateTimestamps();
  }

  handleGlobalError(error) {
    this.errorCount++;
    
    console.error('Global error:', error);
    
    if (this.errorCount <= this.maxErrors) {
      this.showNotification(
        'An error occurred. Please refresh the page if issues persist.',
        'danger'
      );
    }
    
    // Reset error count after 5 minutes
    setTimeout(() => {
      this.errorCount = Math.max(0, this.errorCount - 1);
    }, 300000);
  }

  // Navigation helpers
  navigateToHome() {
    window.location.href = '/';
  }

  navigateToDashboard() {
    const path = this.isAdminPage() ? '/admin/dashboard' : '/org/dashboard';
    window.location.href = path;
  }

  navigateToUsers() {
    window.location.href = '/users';
  }

  navigateToOrgs() {
    window.location.href = '/orgs';
  }

  // Utility methods
  isDashboardPage() {
    return window.location.pathname.includes('dashboard');
  }

  isAdminPage() {
    return window.location.pathname.includes('admin') || 
           document.body.classList.contains('admin-page');
  }

  toggleTheme() {
    if (this.components.theme) {
      this.components.theme.toggleTheme();
    }
  }

  refreshCurrentPage() {
    if (this.components.ux) {
      this.components.ux.showLoader('Refreshing page...');
    }
    
    setTimeout(() => {
      window.location.reload();
    }, 300);
  }

  refreshDashboardData() {
    if (this.components.dashboard) {
      this.components.dashboard.updateDashboardData();
    }
  }

  updateTimestamps() {
    const timestamps = document.querySelectorAll('[data-timestamp]');
    timestamps.forEach(element => {
      const timestamp = element.getAttribute('data-timestamp');
      if (timestamp) {
        const date = new Date(parseInt(timestamp));
        element.textContent = this.formatRelativeTime(date);
      }
    });
  }

  formatRelativeTime(date) {
    const now = new Date();
    const diff = now - date;
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);

    if (minutes < 1) return 'Just now';
    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    if (days < 7) return `${days}d ago`;
    
    return date.toLocaleDateString();
  }

  showShortcutHelp() {
    if (this.components.ux) {
      this.components.ux.showShortcutHelp();
    }
  }

  showCommandPalette() {
    // Enhanced command palette
    const commands = [
      { name: 'Go to Dashboard', action: () => this.navigateToDashboard(), shortcut: 'g d' },
      { name: 'Go to Users', action: () => this.navigateToUsers(), shortcut: 'g u' },
      { name: 'Go to Organizations', action: () => this.navigateToOrgs(), shortcut: 'g o' },
      { name: 'Toggle Theme', action: () => this.toggleTheme(), shortcut: 'alt t' },
      { name: 'Refresh Page', action: () => this.refreshCurrentPage(), shortcut: 'alt r' },
      { name: 'Show Shortcuts', action: () => this.showShortcutHelp(), shortcut: 'ctrl /' }
    ];

    this.showQuickCommandModal(commands);
  }

  showQuickCommandModal(commands) {
    const modal = document.createElement('div');
    modal.className = 'modal fade';
    modal.innerHTML = `
      <div class="modal-dialog">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">Quick Commands</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
          </div>
          <div class="modal-body">
            <div class="search-input-group mb-3">
              <input type="text" class="form-control" placeholder="Search commands..." id="commandSearch">
            </div>
            <div class="command-list">
              ${commands.map(cmd => `
                <div class="command-item" data-command="${cmd.name.toLowerCase()}">
                  <div class="d-flex justify-content-between align-items-center">
                    <span>${cmd.name}</span>
                    <small class="text-muted">${cmd.shortcut}</small>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(modal);

    const bsModal = new bootstrap.Modal(modal);
    bsModal.show();

    // Setup command search and selection
    const searchInput = modal.querySelector('#commandSearch');
    const commandItems = modal.querySelectorAll('.command-item');

    searchInput.addEventListener('input', (e) => {
      const term = e.target.value.toLowerCase();
      commandItems.forEach(item => {
        const matches = item.getAttribute('data-command').includes(term);
        item.style.display = matches ? '' : 'none';
      });
    });

    commandItems.forEach((item, index) => {
      item.addEventListener('click', () => {
        commands[index].action();
        bsModal.hide();
      });
    });

    // Focus search input
    modal.addEventListener('shown.bs.modal', () => {
      searchInput.focus();
    });

    // Clean up when modal is hidden
    modal.addEventListener('hidden.bs.modal', () => {
      document.body.removeChild(modal);
    });
  }

  showNotification(message, type = 'info') {
    if (this.components.theme) {
      this.components.theme.showToast(message, type);
    } else {
      console.log(`${type.toUpperCase()}: ${message}`);
    }
  }

  announceToScreenReader(message) {
    if (this.components.ux) {
      this.components.ux.announce(message);
    }
  }

  // Public API methods
  getComponent(name) {
    return this.components[name];
  }

  refreshAllTables() {
    if (this.components.dataTables) {
      const tables = document.querySelectorAll('.data-table-enhanced');
      tables.forEach(table => {
        this.components.dataTables.refreshTable(table);
      });
    }
  }

  showConfirmation(message, onConfirm, options = {}) {
    if (this.components.forms) {
      this.components.forms.showConfirmation(message, onConfirm, options);
    } else {
      if (confirm(message)) {
        onConfirm();
      }
    }
  }

  exportData(data, filename, type = 'csv') {
    if (this.components.dataTables && type === 'csv') {
      this.components.dataTables.downloadCSV(data, filename);
    } else {
      console.warn('Export functionality not available');
    }
  }

  // Development and debugging helpers
  getAppState() {
    return {
      config: this.config,
      components: Object.keys(this.components),
      page: {
        path: window.location.pathname,
        isDashboard: this.isDashboardPage(),
        isAdmin: this.isAdminPage()
      },
      performance: {
        errorCount: this.errorCount,
        loadTime: performance.now()
      }
    };
  }

  debug() {
    console.group('Multi-Tenant App Debug Info');
    console.log('App State:', this.getAppState());
    console.log('Components:', this.components);
    console.log('Config:', this.config);
    console.groupEnd();
  }
}

// Initialize the application
document.addEventListener('DOMContentLoaded', () => {
  window.app = new MultiTenantApp();
  
  // Expose debug method globally in development
  if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
    window.debug = () => window.app.debug();
    console.log('Debug mode enabled. Type debug() in console for app information.');
  }
});

// Export for module usage
if (typeof module !== 'undefined' && module.exports) {
  module.exports = MultiTenantApp;
}

// Add global styles for command palette
const style = document.createElement('style');
style.textContent = `
  .command-list {
    max-height: 300px;
    overflow-y: auto;
  }
  
  .command-item {
    padding: 0.75rem;
    border-bottom: 1px solid var(--border-light);
    cursor: pointer;
    transition: background-color 0.2s ease;
  }
  
  .command-item:hover {
    background-color: var(--surface-hover);
  }
  
  .command-item:last-child {
    border-bottom: none;
  }
  
  .app-ready {
    opacity: 1;
    transition: opacity 0.3s ease;
  }
  
  body:not(.app-ready) {
    opacity: 0.9;
  }
`;
document.head.appendChild(style);