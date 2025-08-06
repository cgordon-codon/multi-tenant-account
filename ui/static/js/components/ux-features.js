/**
 * User Experience Features
 * Loading overlays, skeleton screens, page transitions, keyboard shortcuts, context menus
 */

class UXFeaturesManager {
  constructor() {
    this.loadingStates = new Map();
    this.shortcuts = new Map();
    this.contextMenus = new Map();
    this.pageTransitions = true;
    this.init();
  }

  init() {
    this.setupPageTransitions();
    this.setupLoadingOverlays();
    this.setupSkeletonScreens();
    this.setupKeyboardShortcuts();
    this.setupContextMenus();
    this.setupScrollEnhancements();
    this.setupFocusManagement();
    this.setupTooltips();
    this.addUXStyles();
  }

  setupPageTransitions() {
    // Smooth page transitions for modern browsers
    if ('startViewTransition' in document) {
      this.setupViewTransitions();
    } else {
      this.setupFallbackTransitions();
    }
  }

  setupViewTransitions() {
    // Modern view transitions API
    document.addEventListener('click', (e) => {
      const link = e.target.closest('a[href]');
      if (link && this.shouldTransition(link)) {
        e.preventDefault();
        
        if (document.startViewTransition) {
          document.startViewTransition(() => {
            window.location.href = link.href;
          });
        } else {
          window.location.href = link.href;
        }
      }
    });
  }

  setupFallbackTransitions() {
    // Fallback fade transitions
    document.addEventListener('click', (e) => {
      const link = e.target.closest('a[href]');
      if (link && this.shouldTransition(link)) {
        e.preventDefault();
        
        document.body.classList.add('page-transitioning');
        
        setTimeout(() => {
          window.location.href = link.href;
        }, 150);
      }
    });

    // Add transition styles
    const style = document.createElement('style');
    style.textContent = `
      body {
        transition: opacity 0.15s ease-out;
      }
      
      body.page-transitioning {
        opacity: 0.7;
      }
    `;
    document.head.appendChild(style);
  }

  shouldTransition(link) {
    const href = link.getAttribute('href');
    
    // Skip external links, anchors, and special links
    if (!href || 
        href.startsWith('#') || 
        href.startsWith('mailto:') || 
        href.startsWith('tel:') ||
        link.hasAttribute('download') ||
        link.getAttribute('target') === '_blank') {
      return false;
    }

    // Skip if transitioning is disabled
    if (link.hasAttribute('data-no-transition')) {
      return false;
    }

    return true;
  }

  setupLoadingOverlays() {
    // Global loading overlay
    this.createGlobalLoader();
    
    // Form submission loaders
    document.querySelectorAll('form').forEach(form => {
      this.setupFormLoader(form);
    });

    // AJAX request loaders
    this.setupAjaxLoaders();
  }

  createGlobalLoader() {
    if (document.getElementById('globalLoader')) return;

    const loader = document.createElement('div');
    loader.id = 'globalLoader';
    loader.className = 'global-loader';
    loader.innerHTML = `
      <div class="loader-backdrop"></div>
      <div class="loader-content">
        <div class="loader-spinner">
          <div class="spinner-border text-primary" role="status">
            <span class="visually-hidden">Loading...</span>
          </div>
        </div>
        <div class="loader-text mt-3">Loading...</div>
      </div>
    `;
    
    document.body.appendChild(loader);
  }

  showGlobalLoader(text = 'Loading...') {
    const loader = document.getElementById('globalLoader');
    const textElement = loader.querySelector('.loader-text');
    
    textElement.textContent = text;
    loader.classList.add('show');
    document.body.classList.add('loading');
    
    // Auto-hide after 30 seconds to prevent stuck states
    setTimeout(() => {
      this.hideGlobalLoader();
    }, 30000);
  }

  hideGlobalLoader() {
    const loader = document.getElementById('globalLoader');
    loader.classList.remove('show');
    document.body.classList.remove('loading');
  }

  setupFormLoader(form) {
    form.addEventListener('submit', (e) => {
      if (!form.hasAttribute('data-no-loader')) {
        const submitButton = form.querySelector('button[type="submit"], input[type="submit"]');
        if (submitButton) {
          this.showButtonLoader(submitButton);
        }
      }
    });
  }

  showButtonLoader(button, text = null) {
    const originalText = button.innerHTML;
    const loadingText = text || button.getAttribute('data-loading-text') || 'Loading...';
    
    button.setAttribute('data-original-text', originalText);
    button.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status"></span>${loadingText}`;
    button.disabled = true;
    button.classList.add('loading');
  }

  hideButtonLoader(button) {
    const originalText = button.getAttribute('data-original-text');
    if (originalText) {
      button.innerHTML = originalText;
      button.disabled = false;
      button.classList.remove('loading');
      button.removeAttribute('data-original-text');
    }
  }

  setupAjaxLoaders() {
    // Intercept fetch requests to show loading states
    const originalFetch = window.fetch;
    
    window.fetch = async (...args) => {
      const url = args[0];
      const showLoader = !args[1]?.headers?.['X-No-Loader'];
      
      if (showLoader) {
        this.showGlobalLoader('Updating...');
      }
      
      try {
        const response = await originalFetch(...args);
        return response;
      } finally {
        if (showLoader) {
          setTimeout(() => this.hideGlobalLoader(), 500);
        }
      }
    };
  }

  setupSkeletonScreens() {
    // Automatically create skeleton screens for loading content
    const skeletonContainers = document.querySelectorAll('[data-skeleton]');
    
    skeletonContainers.forEach(container => {
      this.createSkeletonScreen(container);
    });
  }

  createSkeletonScreen(container) {
    const skeletonType = container.getAttribute('data-skeleton') || 'card';
    
    const skeleton = document.createElement('div');
    skeleton.className = 'skeleton-screen';
    skeleton.innerHTML = this.getSkeletonHTML(skeletonType);
    
    // Store original content
    const originalContent = container.innerHTML;
    container.setAttribute('data-original-content', originalContent);
    
    // Show skeleton
    container.innerHTML = '';
    container.appendChild(skeleton);
    
    // Auto-restore after delay (for demo)
    setTimeout(() => {
      this.hideSkeletonScreen(container);
    }, 2000);
  }

  getSkeletonHTML(type) {
    switch (type) {
      case 'card':
        return `
          <div class="card">
            <div class="card-body">
              <div class="skeleton-line skeleton-title"></div>
              <div class="skeleton-line skeleton-text"></div>
              <div class="skeleton-line skeleton-text short"></div>
              <div class="skeleton-button"></div>
            </div>
          </div>
        `;
      case 'table':
        return `
          <div class="table-responsive">
            <table class="table">
              <thead>
                <tr>
                  <th><div class="skeleton-line"></div></th>
                  <th><div class="skeleton-line"></div></th>
                  <th><div class="skeleton-line"></div></th>
                </tr>
              </thead>
              <tbody>
                ${Array(5).fill().map(() => `
                  <tr>
                    <td><div class="skeleton-line"></div></td>
                    <td><div class="skeleton-line"></div></td>
                    <td><div class="skeleton-line"></div></td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        `;
      case 'list':
        return `
          <div class="list-group">
            ${Array(4).fill().map(() => `
              <div class="list-group-item">
                <div class="d-flex align-items-center">
                  <div class="skeleton-avatar me-3"></div>
                  <div class="flex-grow-1">
                    <div class="skeleton-line"></div>
                    <div class="skeleton-line short"></div>
                  </div>
                </div>
              </div>
            `).join('')}
          </div>
        `;
      default:
        return `
          <div class="skeleton-line skeleton-title"></div>
          <div class="skeleton-line skeleton-text"></div>
          <div class="skeleton-line skeleton-text short"></div>
        `;
    }
  }

  hideSkeletonScreen(container) {
    const originalContent = container.getAttribute('data-original-content');
    if (originalContent) {
      container.innerHTML = originalContent;
      container.removeAttribute('data-original-content');
    }
  }

  setupKeyboardShortcuts() {
    // Register common shortcuts
    this.registerShortcut('ctrl+/', () => this.showShortcutHelp());
    this.registerShortcut('alt+s', () => this.focusSearch());  
    this.registerShortcut('alt+n', () => this.focusNavigation());
    this.registerShortcut('ctrl+k', () => this.showCommandPalette());
    this.registerShortcut('esc', () => this.closeModalsAndMenus());

    // Dashboard-specific shortcuts
    if (this.isDashboardPage()) {
      this.registerShortcut('g d', () => this.navigateTo('/dashboard'));
      this.registerShortcut('g u', () => this.navigateTo('/users'));
      this.registerShortcut('g o', () => this.navigateTo('/orgs'));
      this.registerShortcut('c n', () => this.clickElement('[href*="create"]'));
    }

    // Global keydown handler
    document.addEventListener('keydown', (e) => {
      this.handleKeyboardShortcut(e);
    });

    // Show shortcuts hint
    this.createShortcutHint();
  }

  registerShortcut(combination, callback) {
    this.shortcuts.set(combination.toLowerCase(), callback);
  }

  handleKeyboardShortcut(e) {
    // Don't trigger shortcuts when typing in inputs
    if (e.target.matches('input, textarea, select, [contenteditable]')) {
      return;
    }

    const combination = this.getKeyCombination(e);
    const callback = this.shortcuts.get(combination);
    
    if (callback) {
      e.preventDefault();
      callback();
    }
  }

  getKeyCombination(e) {
    const parts = [];
    
    if (e.ctrlKey || e.metaKey) parts.push('ctrl');
    if (e.altKey) parts.push('alt');
    if (e.shiftKey) parts.push('shift');
    
    const key = e.key.toLowerCase();
    if (key !== 'control' && key !== 'alt' && key !== 'shift' && key !== 'meta') {
      parts.push(key);
    }
    
    return parts.join('+');
  }

  showShortcutHelp() {
    if (document.getElementById('shortcutModal')) {
      new bootstrap.Modal(document.getElementById('shortcutModal')).show();
      return;
    }

    const modal = document.createElement('div');
    modal.className = 'modal fade';
    modal.id = 'shortcutModal';
    modal.innerHTML = `
      <div class="modal-dialog modal-lg">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">Keyboard Shortcuts</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
          </div>
          <div class="modal-body">
            <div class="row">
              <div class="col-md-6">
                <h6>General</h6>
                <div class="shortcut-list">
                  <div class="shortcut-item">
                    <kbd>Ctrl</kbd> + <kbd>/</kbd>
                    <span>Show this help</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>Alt</kbd> + <kbd>S</kbd>
                    <span>Focus search</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>Alt</kbd> + <kbd>N</kbd>
                    <span>Focus navigation</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>Esc</kbd>
                    <span>Close modals/menus</span>
                  </div>
                </div>
              </div>
              <div class="col-md-6">
                <h6>Navigation</h6>
                <div class="shortcut-list">
                  <div class="shortcut-item">
                    <kbd>G</kbd> + <kbd>D</kbd>
                    <span>Go to Dashboard</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>G</kbd> + <kbd>U</kbd>
                    <span>Go to Users</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>G</kbd> + <kbd>O</kbd>
                    <span>Go to Organizations</span>
                  </div>
                  <div class="shortcut-item">
                    <kbd>C</kbd> + <kbd>N</kbd>
                    <span>Create new</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(modal);
    new bootstrap.Modal(modal).show();
  }

  createShortcutHint() {
    if (document.querySelector('.keyboard-hint')) return;

    const hint = document.createElement('div');
    hint.className = 'keyboard-hint';
    hint.innerHTML = `
      <button class="btn btn-link btn-sm" onclick="window.uxFeatures.showShortcutHelp()">
        <i class="fas fa-keyboard me-1"></i>
        <kbd>Ctrl</kbd> + <kbd>/</kbd> for shortcuts
      </button>
    `;

    document.body.appendChild(hint);
  }

  focusSearch() {
    const searchInput = document.querySelector('input[type="search"], input[placeholder*="search" i], .search-filter');
    if (searchInput) {
      searchInput.focus();
      searchInput.select();
    }
  }

  focusNavigation() {
    const navLink = document.querySelector('.navbar-nav .nav-link, .sidebar-nav .nav-link');
    if (navLink) {
      navLink.focus();
    }
  }

  showCommandPalette() {
    // Simple command palette (could be enhanced with search)
    if (window.modernTheme) {
      window.modernTheme.showToast('Command palette feature coming soon! Try Ctrl+/ for shortcuts.', 'info');
    }
  }

  closeModalsAndMenus() {
    // Close Bootstrap modals
    const modals = document.querySelectorAll('.modal.show');
    modals.forEach(modal => {
      const modalInstance = bootstrap.Modal.getInstance(modal);
      if (modalInstance) modalInstance.hide();
    });

    // Close dropdowns
    const dropdowns = document.querySelectorAll('.dropdown-menu.show');
    dropdowns.forEach(dropdown => {
      const toggle = dropdown.previousElementSibling;
      if (toggle) toggle.click();
    });

    // Close context menus
    this.hideAllContextMenus();
  }

  navigateTo(path) {
    if (path.startsWith('/')) {
      window.location.href = path;
    }
  }

  clickElement(selector) {
    const element = document.querySelector(selector);
    if (element) {
      element.click();
    }
  }

  setupContextMenus() {
    // Setup context menus for data tables and cards
    document.addEventListener('contextmenu', (e) => {
      this.handleContextMenu(e);
    });

    // Hide context menus on click elsewhere
    document.addEventListener('click', () => {
      this.hideAllContextMenus();
    });
  }

  handleContextMenu(e) {
    const target = e.target.closest('[data-context-menu], .data-table-enhanced tbody tr, .card');
    
    if (target) {
      e.preventDefault();
      this.showContextMenu(e, target);
    }
  }

  showContextMenu(e, target) {
    this.hideAllContextMenus();

    const menu = this.createContextMenu(target);
    menu.style.left = e.pageX + 'px';
    menu.style.top = e.pageY + 'px';
    
    document.body.appendChild(menu);
    
    // Adjust position if menu goes off screen
    const rect = menu.getBoundingClientRect();
    if (rect.right > window.innerWidth) {
      menu.style.left = (e.pageX - rect.width) + 'px';
    }
    if (rect.bottom > window.innerHeight) {
      menu.style.top = (e.pageY - rect.height) + 'px';
    }

    // Store reference
    this.contextMenus.set(target, menu);
  }

  createContextMenu(target) {
    const menu = document.createElement('div');
    menu.className = 'context-menu';
    
    let menuItems = [];

    if (target.closest('.data-table-enhanced')) {
      menuItems = [
        { icon: 'eye', text: 'View Details', action: () => this.viewRowDetails(target) },
        { icon: 'edit', text: 'Edit', action: () => this.editRow(target) },
        { divider: true },
        { icon: 'copy', text: 'Copy Row', action: () => this.copyRow(target) },
        { icon: 'trash', text: 'Delete', action: () => this.deleteRow(target), danger: true }
      ];
    } else if (target.classList.contains('card')) {
      menuItems = [
        { icon: 'external-link-alt', text: 'Open', action: () => this.openCard(target) },
        { icon: 'bookmark', text: 'Bookmark', action: () => this.bookmarkCard(target) },
        { divider: true },
        { icon: 'share', text: 'Share', action: () => this.shareCard(target) }
      ];
    } else {
      menuItems = [
        { icon: 'info-circle', text: 'Properties', action: () => this.showProperties(target) }
      ];
    }

    menu.innerHTML = menuItems.map(item => {
      if (item.divider) {
        return '<hr class="context-menu-divider">';
      }
      
      const dangerClass = item.danger ? 'text-danger' : '';
      return `
        <button class="context-menu-item ${dangerClass}" onclick="this.parentNode.remove(); (${item.action.toString()})()">
          <i class="fas fa-${item.icon} me-2"></i>
          ${item.text}
        </button>
      `;
    }).join('');

    return menu;
  }

  hideAllContextMenus() {
    document.querySelectorAll('.context-menu').forEach(menu => {
      menu.remove();
    });
    this.contextMenus.clear();
  }

  // Context menu actions
  viewRowDetails(row) {
    if (window.modernTheme) {
      window.modernTheme.showToast('View details feature would open here', 'info');
    }
  }

  editRow(row) {
    if (window.modernTheme) {
      window.modernTheme.showToast('Edit form would open here', 'info');
    }
  }

  copyRow(row) {
    const cells = Array.from(row.cells).map(cell => cell.textContent.trim());
    navigator.clipboard.writeText(cells.join('\t')).then(() => {
      if (window.modernTheme) {
        window.modernTheme.showToast('Row copied to clipboard', 'success');
      }
    });
  }

  deleteRow(row) {
    if (window.formManager) {
      window.formManager.showConfirmation(
        'Are you sure you want to delete this row?',
        () => {
          row.remove();
          if (window.modernTheme) {
            window.modernTheme.showToast('Row deleted', 'success');
          }
        },
        { type: 'danger', confirmText: 'Delete', buttonClass: 'btn-danger' }
      );
    }
  }

  openCard(card) {
    const link = card.querySelector('a');
    if (link) {
      link.click();
    }
  }

  bookmarkCard(card) {
    card.classList.toggle('bookmarked');
    const isBookmarked = card.classList.contains('bookmarked');
    
    if (window.modernTheme) {
      window.modernTheme.showToast(
        isBookmarked ? 'Card bookmarked' : 'Bookmark removed', 
        'success'
      );
    }
  }

  shareCard(card) {
    if (navigator.share) {
      navigator.share({
        title: card.querySelector('.card-title')?.textContent || 'Shared content',
        url: window.location.href
      });
    } else {
      if (window.modernTheme) {
        window.modernTheme.showToast('Share URL copied to clipboard', 'success');
      }
    }
  }

  showProperties(element) {
    if (window.modernTheme) {
      window.modernTheme.showToast('Properties panel would open here', 'info');
    }
  }

  setupScrollEnhancements() {
    // Smooth scroll for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(link => {
      link.addEventListener('click', (e) => {
        const targetId = link.getAttribute('href').substring(1);
        const target = document.getElementById(targetId);
        
        if (target) {
          e.preventDefault();
          target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });

    // Back to top button
    this.createBackToTopButton();

    // Scroll progress indicator
    this.createScrollProgress();
  }

  createBackToTopButton() {
    if (document.querySelector('.back-to-top')) return;

    const button = document.createElement('button');
    button.className = 'back-to-top';
    button.innerHTML = '<i class="fas fa-chevron-up"></i>';
    button.setAttribute('aria-label', 'Back to top');
    button.title = 'Back to top';
    
    button.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    document.body.appendChild(button);

    // Show/hide based on scroll position
    window.addEventListener('scroll', () => {
      if (window.pageYOffset > 300) {
        button.classList.add('show');
      } else {
        button.classList.remove('show');
      }
    });
  }

  createScrollProgress() {
    if (document.querySelector('.scroll-progress')) return;

    const progress = document.createElement('div');
    progress.className = 'scroll-progress';
    document.body.appendChild(progress);

    window.addEventListener('scroll', () => {
      const scrollPercent = (window.pageYOffset / (document.body.scrollHeight - window.innerHeight)) * 100;
      progress.style.width = Math.min(scrollPercent, 100) + '%';
    });
  }

  setupFocusManagement() {
    // Focus trap for modals
    document.addEventListener('shown.bs.modal', (e) => {
      this.trapFocus(e.target);
    });

    // Skip to content link
    this.createSkipToContentLink();
  }

  trapFocus(modal) {
    const focusableElements = modal.querySelectorAll(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    
    const firstElement = focusableElements[0];
    const lastElement = focusableElements[focusableElements.length - 1];

    modal.addEventListener('keydown', (e) => {
      if (e.key === 'Tab') {
        if (e.shiftKey) {
          if (document.activeElement === firstElement) {
            e.preventDefault();
            lastElement.focus();
          }
        } else {
          if (document.activeElement === lastElement) {
            e.preventDefault();
            firstElement.focus();
          }
        }
      }
    });

    firstElement?.focus();
  }

  createSkipToContentLink() {
    if (document.querySelector('.skip-to-content')) return;

    const skipLink = document.createElement('a');
    skipLink.className = 'skip-to-content';
    skipLink.href = '#main-content';
    skipLink.textContent = 'Skip to main content';
    
    skipLink.addEventListener('click', (e) => {
      e.preventDefault();
      const target = document.getElementById('main-content');
      if (target) {
        target.focus();
        target.scrollIntoView({ behavior: 'smooth' });
      }
    });

    document.body.insertBefore(skipLink, document.body.firstChild);
  }

  setupTooltips() {
    // Initialize Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
      return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Add helpful tooltips to common elements
    this.addAutomaticTooltips();
  }

  addAutomaticTooltips() {
    // Add tooltips to truncated text
    document.querySelectorAll('.text-truncate').forEach(element => {
      if (element.scrollWidth > element.clientWidth) {
        element.setAttribute('title', element.textContent);
        element.setAttribute('data-bs-toggle', 'tooltip');
        new bootstrap.Tooltip(element);
      }
    });

    // Add tooltips to icon-only buttons
    document.querySelectorAll('button:not([title]):not([aria-label])').forEach(button => {
      const icon = button.querySelector('i[class*="fa-"]');
      if (icon && button.textContent.trim().length < 3) {
        const iconClass = Array.from(icon.classList).find(cls => cls.startsWith('fa-'));
        if (iconClass) {
          const tooltip = this.getIconTooltip(iconClass);
          if (tooltip) {
            button.setAttribute('title', tooltip);
            button.setAttribute('data-bs-toggle', 'tooltip');
            new bootstrap.Tooltip(button);
          }
        }
      }
    });
  }

  getIconTooltip(iconClass) {
    const tooltips = {
      'fa-edit': 'Edit',
      'fa-trash': 'Delete',
      'fa-eye': 'View',
      'fa-download': 'Download',
      'fa-upload': 'Upload',
      'fa-search': 'Search',
      'fa-filter': 'Filter',
      'fa-sort': 'Sort',
      'fa-refresh': 'Refresh',
      'fa-sync': 'Sync',
      'fa-settings': 'Settings',
      'fa-cog': 'Settings',
      'fa-plus': 'Add',
      'fa-minus': 'Remove',
      'fa-copy': 'Copy',
      'fa-share': 'Share',
      'fa-bookmark': 'Bookmark',
      'fa-heart': 'Favorite',
      'fa-star': 'Star',
      'fa-flag': 'Flag',
      'fa-bell': 'Notifications',
      'fa-user': 'User',
      'fa-users': 'Users',
      'fa-home': 'Home',
      'fa-dashboard': 'Dashboard',
      'fa-chart': 'Chart',
      'fa-table': 'Table',
      'fa-list': 'List',
      'fa-grid': 'Grid'
    };

    return tooltips[iconClass] || null;
  }

  addUXStyles() {
    if (document.querySelector('#ux-features-styles')) return;

    const style = document.createElement('style');
    style.id = 'ux-features-styles';
    style.textContent = `
      /* Global Loader */
      .global-loader {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
        opacity: 0;
        visibility: hidden;
        transition: all 0.3s ease;
      }
      
      .global-loader.show {
        opacity: 1;
        visibility: visible;
      }
      
      .loader-backdrop {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(255, 255, 255, 0.9);
        backdrop-filter: blur(2px);
      }
      
      .loader-content {
        position: relative;
        text-align: center;
        z-index: 1;
      }
      
      .loader-text {
        color: var(--text-muted);
        font-weight: 500;
      }
      
      /* Skeleton Screens */
      .skeleton-screen {
        animation: skeleton-loading 1.5s ease-in-out infinite alternate;
      }
      
      .skeleton-line {
        height: 1rem;
        background: linear-gradient(90deg, var(--gray-200) 25%, var(--gray-100) 50%, var(--gray-200) 75%);
        border-radius: var(--radius-sm);
        margin-bottom: 0.75rem;
        animation: skeleton-shimmer 1.5s ease-in-out infinite;
      }
      
      .skeleton-title {
        height: 1.5rem;
        width: 70%;
      }
      
      .skeleton-text {
        width: 100%;
      }
      
      .skeleton-text.short {
        width: 60%;
      }
      
      .skeleton-button {
        height: 2.25rem;
        width: 120px;
        background: linear-gradient(90deg, var(--gray-200) 25%, var(--gray-100) 50%, var(--gray-200) 75%);
        border-radius: var(--radius-md);
        animation: skeleton-shimmer 1.5s ease-in-out infinite;
      }
      
      .skeleton-avatar {
        width: 48px;
        height: 48px;
        border-radius: 50%;
        background: linear-gradient(90deg, var(--gray-200) 25%, var(--gray-100) 50%, var(--gray-200) 75%);
        animation: skeleton-shimmer 1.5s ease-in-out infinite;
      }
      
      @keyframes skeleton-shimmer {
        0% {
          background-position: -200px 0;
        }
        100% {
          background-position: calc(200px + 100%) 0;
        }
      }
      
      /* Context Menu */
      .context-menu {
        position: absolute;
        background: white;
        border: 1px solid var(--border-light);
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-lg);
        z-index: 1070;
        min-width: 160px;
        padding: 0.5rem 0;
      }
      
      .context-menu-item {
        display: flex;
        align-items: center;
        width: 100%;
        padding: 0.5rem 1rem;
        border: none;
        background: none;
        text-align: left;
        color: var(--text-primary);
        transition: all 0.2s ease;
        cursor: pointer;
      }
      
      .context-menu-item:hover {
        background: var(--gray-50);
      }
      
      .context-menu-item.text-danger:hover {
        background: var(--danger-50);
      }
      
      .context-menu-divider {
        margin: 0.5rem 0;
        border-color: var(--border-light);
      }
      
      /* Keyboard Shortcuts */
      .keyboard-hint {
        position: fixed;
        bottom: 20px;
        left: 20px;
        z-index: 1050;
        opacity: 0.7;
        transition: opacity 0.3s ease;
      }
      
      .keyboard-hint:hover {
        opacity: 1;
      }
      
      .shortcut-list {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      
      .shortcut-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.5rem 0;
      }
      
      .shortcut-item kbd {
        background: var(--gray-100);
        border: 1px solid var(--gray-300);
        border-radius: var(--radius-sm);
        padding: 0.25rem 0.5rem;
        font-size: 0.75rem;
        font-family: var(--font-family-mono);
      }
      
      /* Back to Top */
      .back-to-top {
        position: fixed;
        bottom: 30px;
        right: 30px;
        width: 50px;
        height: 50px;
        background: var(--primary-500);
        color: white;
        border: none;
        border-radius: 50%;
        box-shadow: var(--shadow-lg);
        cursor: pointer;
        opacity: 0;
        visibility: hidden;
        transform: translateY(20px);
        transition: all 0.3s ease;
        z-index: 1040;
      }
      
      .back-to-top.show {
        opacity: 1;
        visibility: visible;
        transform: translateY(0);
      }
      
      .back-to-top:hover {
        background: var(--primary-600);
        transform: translateY(-2px);
      }
      
      /* Scroll Progress */
      .scroll-progress {
        position: fixed;
        top: 0;
        left: 0;
        width: 0%;
        height: 3px;
        background: linear-gradient(90deg, var(--primary-500), var(--secondary-500));
        z-index: 1060;
        transition: width 0.1s ease;
      }
      
      /* Skip to Content */
      .skip-to-content {
        position: absolute;
        top: -40px;
        left: 6px;
        background: var(--primary-600);
        color: white;
        padding: 8px;
        text-decoration: none;
        border-radius: var(--radius-md);
        z-index: 1070;
        transition: top 0.3s ease;
      }
      
      .skip-to-content:focus {
        top: 6px;
        color: white;
      }
      
      /* Page Transitions */
      @media (prefers-reduced-motion: no-preference) {
        .page-transitioning {
          opacity: 0.7;
          transform: scale(0.98);
        }
      }
      
      /* Focus Enhancements */
      .focus-ring:focus {
        outline: 2px solid var(--primary-500);
        outline-offset: 2px;
      }
      
      /* Loading States */
      .loading {
        pointer-events: none;
        user-select: none;
      }
      
      .btn.loading {
        opacity: 0.7;
      }
      
      /* Reduced Motion Support */
      @media (prefers-reduced-motion: reduce) {
        .skeleton-line,
        .skeleton-button,
        .skeleton-avatar {
          animation: none;
        }
        
        .global-loader,
        .back-to-top,
        .context-menu {
          transition: none;
        }
      }
      
      /* High Contrast Support */
      @media (prefers-contrast: high) {
        .context-menu {
          border-width: 2px;
        }
        
        .skeleton-line,
        .skeleton-button,
        .skeleton-avatar {
          background: var(--gray-400);
        }
      }
    `;
    document.head.appendChild(style);
  }

  // Utility methods
  isDashboardPage() {
    const path = window.location.pathname;
    return path.includes('dashboard') || 
           path.includes('admin') || 
           path.includes('org');
  }

  // Public API methods
  showLoader(text) {
    this.showGlobalLoader(text);
  }

  hideLoader() {
    this.hideGlobalLoader();
  }

  showSkeleton(container, type) {
    this.createSkeletonScreen(container, type);
  }

  hideSkeleton(container) {
    this.hideSkeletonScreen(container);
  }

  addShortcut(combination, callback) {
    this.registerShortcut(combination, callback);
  }

  removeShortcut(combination) {
    this.shortcuts.delete(combination.toLowerCase());
  }

  showContextMenu(e, target, items) {
    // Custom context menu with provided items
    this.handleContextMenu(e, target, items);
  }

  announce(message, priority = 'polite') {
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', priority);
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = message;
    document.body.appendChild(announcement);
    
    setTimeout(() => {
      document.body.removeChild(announcement);
    }, 1000);
  }
}

// Initialize UX features manager
document.addEventListener('DOMContentLoaded', () => {
  window.uxFeatures = new UXFeaturesManager();
});

// Export for use in other scripts
window.UXFeaturesManager = UXFeaturesManager;