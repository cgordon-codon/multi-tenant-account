/**
 * Enhanced Navigation Component
 * Handles collapsible sidebar, mobile navigation, breadcrumbs, and user dropdown
 */

class NavigationManager {
  constructor() {
    this.sidebarState = localStorage.getItem('sidebar-collapsed') === 'true';
    this.init();
  }

  init() {
    this.createSidebarNavigation();
    this.createBreadcrumbNavigation();
    this.createUserDropdown();
    this.setupMobileNavigation();
    this.setupKeyboardShortcuts();
    this.restoreSidebarState();
  }

  createSidebarNavigation() {
    // Check if we're on a dashboard page
    if (!this.isDashboardPage()) return;

    const mainContent = document.getElementById('main-content');
    if (!mainContent) return;

    // Create sidebar HTML
    const sidebar = document.createElement('div');
    sidebar.className = 'sidebar';
    sidebar.id = 'sidebar';
    sidebar.innerHTML = this.getSidebarHTML();

    // Create main wrapper with sidebar
    const wrapper = document.createElement('div');
    wrapper.className = 'dashboard-wrapper';
    
    // Insert sidebar before main content
    mainContent.parentNode.insertBefore(wrapper, mainContent);
    wrapper.appendChild(sidebar);
    wrapper.appendChild(mainContent);

    // Add sidebar toggle functionality
    this.setupSidebarToggle();
    this.addSidebarStyles();
  }

  getSidebarHTML() {
    const isAdmin = document.body.classList.contains('admin-page') || 
                   window.location.pathname.includes('admin');

    if (isAdmin) {
      return `
        <div class="sidebar-header">
          <div class="sidebar-brand">
            <i class="fas fa-layer-group"></i>
            <span class="brand-text">Admin Panel</span>
          </div>
          <button class="sidebar-toggle" id="sidebarToggle" aria-label="Toggle sidebar">
            <i class="fas fa-bars"></i>
          </button>
        </div>
        <nav class="sidebar-nav">
          <ul class="nav-list">
            <li class="nav-item">
              <a href="/admin/dashboard" class="nav-link ${window.location.pathname.includes('dashboard') ? 'active' : ''}">
                <i class="fas fa-tachometer-alt"></i>
                <span class="nav-text">Dashboard</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/orgs" class="nav-link ${window.location.pathname.includes('orgs') && !window.location.pathname.includes('create') ? 'active' : ''}">
                <i class="fas fa-building"></i>
                <span class="nav-text">Organizations</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/orgs/create" class="nav-link ${window.location.pathname.includes('create') ? 'active' : ''}">
                <i class="fas fa-plus"></i>
                <span class="nav-text">New Organization</span>
              </a>
            </li>
            <li class="nav-divider"></li>
            <li class="nav-item">
              <a href="/admin/analytics" class="nav-link">
                <i class="fas fa-chart-bar"></i>
                <span class="nav-text">Analytics</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/admin/settings" class="nav-link">
                <i class="fas fa-cog"></i>
                <span class="nav-text">Settings</span>
              </a>
            </li>
          </ul>
        </nav>
      `;
    } else {
      return `
        <div class="sidebar-header">
          <div class="sidebar-brand">
            <i class="fas fa-building"></i>
            <span class="brand-text">Organization</span>
          </div>
          <button class="sidebar-toggle" id="sidebarToggle" aria-label="Toggle sidebar">
            <i class="fas fa-bars"></i>
          </button>
        </div>
        <nav class="sidebar-nav">
          <ul class="nav-list">
            <li class="nav-item">
              <a href="/org/dashboard" class="nav-link ${window.location.pathname.includes('dashboard') ? 'active' : ''}">
                <i class="fas fa-tachometer-alt"></i>
                <span class="nav-text">Dashboard</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/users" class="nav-link ${window.location.pathname.includes('users') && !window.location.pathname.includes('create') ? 'active' : ''}">
                <i class="fas fa-users"></i>
                <span class="nav-text">Users</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/users/create" class="nav-link ${window.location.pathname.includes('create') ? 'active' : ''}">
                <i class="fas fa-user-plus"></i>
                <span class="nav-text">Add User</span>
              </a>
            </li>
            <li class="nav-divider"></li>
            <li class="nav-item">
              <a href="/org/data-generation" class="nav-link">
                <i class="fas fa-database"></i>
                <span class="nav-text">Data Generation</span>
              </a>
            </li>
            <li class="nav-item">
              <a href="/org/reports" class="nav-link">
                <i class="fas fa-file-alt"></i>
                <span class="nav-text">Reports</span>
              </a>
            </li>
          </ul>
        </nav>
      `;
    }
  }

  setupSidebarToggle() {
    const toggleButton = document.getElementById('sidebarToggle');
    const sidebar = document.getElementById('sidebar');
    
    if (toggleButton && sidebar) {
      toggleButton.addEventListener('click', () => {
        this.toggleSidebar();
      });
    }
  }

  toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const wrapper = document.querySelector('.dashboard-wrapper');
    
    if (sidebar && wrapper) {
      this.sidebarState = !this.sidebarState;
      
      if (this.sidebarState) {
        sidebar.classList.add('collapsed');
        wrapper.classList.add('sidebar-collapsed');
      } else {
        sidebar.classList.remove('collapsed');
        wrapper.classList.remove('sidebar-collapsed');
      }
      
      localStorage.setItem('sidebar-collapsed', this.sidebarState.toString());
      
      // Announce to screen readers
      const announcement = this.sidebarState ? 'Sidebar collapsed' : 'Sidebar expanded';
      this.announceToScreenReader(announcement);
    }
  }

  restoreSidebarState() {
    if (this.sidebarState) {
      const sidebar = document.getElementById('sidebar');
      const wrapper = document.querySelector('.dashboard-wrapper');
      
      if (sidebar && wrapper) {
        sidebar.classList.add('collapsed');
        wrapper.classList.add('sidebar-collapsed');
      }
    }
  }

  createBreadcrumbNavigation() {
    if (!this.isDashboardPage()) return;

    const breadcrumbs = this.generateBreadcrumbs();
    if (breadcrumbs.length <= 1) return;

    const breadcrumbContainer = document.createElement('nav');
    breadcrumbContainer.className = 'breadcrumb-nav';
    breadcrumbContainer.setAttribute('aria-label', 'Breadcrumb');

    const breadcrumbList = document.createElement('ol');
    breadcrumbList.className = 'breadcrumb';

    breadcrumbs.forEach((crumb, index) => {
      const li = document.createElement('li');
      li.className = `breadcrumb-item ${index === breadcrumbs.length - 1 ? 'active' : ''}`;
      
      if (index === breadcrumbs.length - 1) {
        li.textContent = crumb.text;
        li.setAttribute('aria-current', 'page');
      } else {
        const link = document.createElement('a');
        link.href = crumb.url;
        link.textContent = crumb.text;
        li.appendChild(link);
      }
      
      breadcrumbList.appendChild(li);
    });

    breadcrumbContainer.appendChild(breadcrumbList);
    
    // Insert breadcrumbs at the top of main content
    const mainContent = document.getElementById('main-content');
    if (mainContent && mainContent.firstChild) {
      mainContent.insertBefore(breadcrumbContainer, mainContent.firstChild);
    }
  }

  generateBreadcrumbs() {
    const path = window.location.pathname;
    const segments = path.split('/').filter(segment => segment);
    const breadcrumbs = [{ text: 'Home', url: '/' }];

    let currentPath = '';
    
    segments.forEach((segment, index) => {
      currentPath += '/' + segment;
      
      let text = segment.charAt(0).toUpperCase() + segment.slice(1);
      
      // Custom mappings for better readability
      const mappings = {
        'admin': 'Admin',
        'orgs': 'Organizations',
        'users': 'Users',
        'dashboard': 'Dashboard',
        'create': 'Create',
        'list': 'List'
      };
      
      text = mappings[segment] || text.replace(/[-_]/g, ' ');
      
      breadcrumbs.push({
        text: text,
        url: currentPath
      });
    });

    return breadcrumbs;
  }

  createUserDropdown() {
    // Find existing user info in navbar
    const navbar = document.querySelector('.navbar');
    const userInfo = navbar?.querySelector('.navbar-text');
    
    if (!userInfo) return;

    // Create dropdown structure
    const dropdown = document.createElement('div');
    dropdown.className = 'dropdown';
    
    const button = document.createElement('button');
    button.className = 'btn btn-link nav-link dropdown-toggle user-dropdown';
    button.setAttribute('data-bs-toggle', 'dropdown');
    button.setAttribute('aria-expanded', 'false');
    button.innerHTML = userInfo.innerHTML;
    
    const menu = document.createElement('ul');
    menu.className = 'dropdown-menu dropdown-menu-end';
    menu.innerHTML = `
      <li><h6 class="dropdown-header">Account</h6></li>
      <li><a class="dropdown-item" href="/profile"><i class="fas fa-user me-2"></i>Profile</a></li>
      <li><a class="dropdown-item" href="/settings"><i class="fas fa-cog me-2"></i>Settings</a></li>
      <li><a class="dropdown-item" href="/help"><i class="fas fa-question-circle me-2"></i>Help</a></li>
      <li><hr class="dropdown-divider"></li>
      <li><a class="dropdown-item text-danger" href="${this.getLogoutUrl()}"><i class="fas fa-sign-out-alt me-2"></i>Logout</a></li>
    `;
    
    dropdown.appendChild(button);
    dropdown.appendChild(menu);
    
    // Replace existing user info
    userInfo.parentNode.replaceChild(dropdown, userInfo);
  }

  getLogoutUrl() {
    return window.location.pathname.includes('admin') ? '/admin/logout' : '/org/logout';
  }

  setupMobileNavigation() {
    // Enhance existing mobile navigation
    const navbarToggler = document.querySelector('.navbar-toggler');
    const navbarCollapse = document.querySelector('.navbar-collapse');
    
    if (navbarToggler && navbarCollapse) {
      // Close mobile menu when clicking outside
      document.addEventListener('click', (e) => {
        if (!navbarToggler.contains(e.target) && 
            !navbarCollapse.contains(e.target) && 
            navbarCollapse.classList.contains('show')) {
          navbarToggler.click();
        }
      });

      // Close mobile menu when pressing Escape
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && navbarCollapse.classList.contains('show')) {
          navbarToggler.click();
        }
      });
    }
  }

  setupKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
      // Alt + S to toggle sidebar
      if (e.altKey && e.key === 's') {
        e.preventDefault();
        this.toggleSidebar();
      }
      
      // Alt + M to toggle mobile menu
      if (e.altKey && e.key === 'm') {
        e.preventDefault();
        const navbarToggler = document.querySelector('.navbar-toggler');
        if (navbarToggler) navbarToggler.click();
      }
    });
  }

  addSidebarStyles() {
    const style = document.createElement('style');
    style.textContent = `
      .dashboard-wrapper {
        display: flex;
        min-height: calc(100vh - 120px);
        transition: all 0.3s ease;
      }
      
      .sidebar {
        width: 260px;
        background: linear-gradient(180deg, var(--primary-600) 0%, var(--primary-700) 100%);
        color: white;
        transition: all 0.3s ease;
        box-shadow: 2px 0 10px rgba(0,0,0,0.1);
        position: relative;
        z-index: 1000;
      }
      
      .sidebar.collapsed {
        width: 70px;
      }
      
      .sidebar-header {
        padding: 1.5rem 1rem;
        border-bottom: 1px solid rgba(255,255,255,0.1);
        display: flex;
        align-items: center;
        justify-content: space-between;
      }
      
      .sidebar-brand {
        display: flex;
        align-items: center;
        font-weight: 600;
        font-size: 1.1rem;
      }
      
      .sidebar-brand i {
        margin-right: 0.75rem;
        font-size: 1.25rem;
        color: var(--primary-200);
      }
      
      .sidebar-toggle {
        background: none;
        border: none;
        color: white;
        font-size: 1.1rem;
        padding: 0.5rem;
        border-radius: var(--radius-md);
        transition: all 0.2s ease;
        cursor: pointer;
      }
      
      .sidebar-toggle:hover {
        background: rgba(255,255,255,0.1);
      }
      
      .sidebar-nav {
        padding: 1rem 0;
      }
      
      .nav-list {
        list-style: none;
        padding: 0;
        margin: 0;
      }
      
      .nav-item {
        margin: 0.25rem 0;
      }
      
      .nav-link {
        display: flex;
        align-items: center;
        padding: 0.75rem 1rem;
        color: rgba(255,255,255,0.8);
        text-decoration: none;
        transition: all 0.2s ease;
        border-radius: 0;
        position: relative;
      }
      
      .nav-link:hover {
        background: rgba(255,255,255,0.1);
        color: white;
      }
      
      .nav-link.active {
        background: rgba(255,255,255,0.15);
        color: white;
        font-weight: 500;
      }
      
      .nav-link.active::before {
        content: '';
        position: absolute;
        left: 0;
        top: 0;
        bottom: 0;
        width: 3px;
        background: var(--primary-200);
      }
      
      .nav-link i {
        margin-right: 0.75rem;
        font-size: 1rem;
        width: 1.25rem;
        text-align: center;
      }
      
      .nav-divider {
        height: 1px;
        background: rgba(255,255,255,0.1);
        margin: 0.5rem 0;
      }
      
      .sidebar.collapsed .brand-text,
      .sidebar.collapsed .nav-text {
        opacity: 0;
        visibility: hidden;
        width: 0;
        transition: all 0.3s ease;
      }
      
      .sidebar.collapsed .sidebar-brand i {
        margin-right: 0;
      }
      
      .sidebar.collapsed .nav-link {
        justify-content: center;
        padding: 0.75rem;
      }
      
      .sidebar.collapsed .nav-link i {
        margin-right: 0;
      }
      
      #main-content {
        flex: 1;
        padding: 2rem;
        transition: all 0.3s ease;
        background: var(--surface-light);
      }
      
      .sidebar-collapsed #main-content {
        margin-left: 0;
      }
      
      .breadcrumb-nav {
        background: white;
        padding: 1rem;
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-sm);
        margin-bottom: 2rem;
      }
      
      .breadcrumb {
        margin: 0;
        background: none;
        padding: 0;
      }
      
      .breadcrumb-item a {
        color: var(--primary-600);
        text-decoration: none;
      }
      
      .breadcrumb-item a:hover {
        color: var(--primary-700);
        text-decoration: underline;
      }
      
      .user-dropdown {
        border: none !important;
        box-shadow: none !important;
      }
      
      .user-dropdown:focus {
        box-shadow: 0 0 0 2px var(--primary-500) !important;
      }
      
      .dropdown-menu {
        box-shadow: var(--shadow-lg);
        border: 1px solid var(--border-light);
      }
      
      .dropdown-item:focus,
      .dropdown-item:hover {
        background: var(--primary-50);
        color: var(--primary-700);
      }
      
      @media (max-width: 768px) {
        .dashboard-wrapper {
          flex-direction: column;
        }
        
        .sidebar {
          width: 100%;
          order: 2;
        }
        
        .sidebar.collapsed {
          width: 100%;
          height: 60px;
          overflow: hidden;
        }
        
        #main-content {
          order: 1;
          padding: 1rem;
        }
        
        .breadcrumb-nav {
          padding: 0.75rem;
          margin-bottom: 1rem;
        }
      }
    `;
    document.head.appendChild(style);
  }

  isDashboardPage() {
    const path = window.location.pathname;
    return path.includes('dashboard') || 
           path.includes('admin') || 
           path.includes('org') ||
           path.includes('users') ||
           path.includes('orgs');
  }

  announceToScreenReader(message) {
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', 'polite');
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = message;
    document.body.appendChild(announcement);
    
    setTimeout(() => {
      document.body.removeChild(announcement);
    }, 1000);
  }
}

// Initialize navigation manager
document.addEventListener('DOMContentLoaded', () => {
  window.navigationManager = new NavigationManager();
});

// Export for use in other scripts
window.NavigationManager = NavigationManager;