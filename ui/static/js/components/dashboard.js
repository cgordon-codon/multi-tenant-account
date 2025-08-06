/**
 * Interactive Dashboard Components
 * Real-time status cards, progress bars, charts, activity feed, and notifications
 */

class DashboardManager {
  constructor() {
    this.animationFrame = null;
    this.counters = new Map();
    this.progressBars = new Map();
    this.init();
  }

  init() {
    this.setupStatusCards();
    this.setupProgressBars();
    this.setupActivityFeed();
    this.setupChartPlaceholders();
    this.setupRefreshButton();
    this.startRealTimeUpdates();
  }

  setupStatusCards() {
    const statusCards = document.querySelectorAll('.status-card, [data-counter]');
    
    statusCards.forEach(card => {
      this.enhanceStatusCard(card);
    });

    // Create demo status cards if none exist on dashboard pages
    if (statusCards.length === 0 && this.isDashboardPage()) {
      this.createDemoStatusCards();
    }
  }

  enhanceStatusCard(card) {
    // Add hover effects and animations
    card.addEventListener('mouseenter', () => {
      card.style.transform = 'translateY(-2px)';
    });

    card.addEventListener('mouseleave', () => {
      card.style.transform = 'translateY(0)';
    });

    // Setup counter animation
    const counterElement = card.querySelector('[data-counter]') || 
                          card.querySelector('.counter-value');
    
    if (counterElement) {
      this.setupCounter(counterElement);
    }

    // Add loading state capability
    if (!card.querySelector('.card-loading')) {
      const loadingOverlay = document.createElement('div');
      loadingOverlay.className = 'card-loading d-none';
      loadingOverlay.innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';
      card.style.position = 'relative';
      card.appendChild(loadingOverlay);
    }
  }

  setupCounter(element) {
    const targetValue = parseInt(element.getAttribute('data-counter')) || 
                       parseInt(element.textContent) || 0;
    const duration = parseInt(element.getAttribute('data-duration')) || 2000;
    const startValue = 0;

    // Store counter info
    this.counters.set(element, {
      startValue,
      targetValue,
      duration,
      startTime: null,
      isAnimating: false
    });

    // Start animation when element comes into view
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting && !this.counters.get(element).isAnimating) {
          this.animateCounter(element);
        }
      });
    }, { threshold: 0.5 });

    observer.observe(element);
  }

  animateCounter(element) {
    const counter = this.counters.get(element);
    if (!counter || counter.isAnimating) return;

    counter.isAnimating = true;
    counter.startTime = performance.now();

    const animate = (currentTime) => {
      const elapsed = currentTime - counter.startTime;
      const progress = Math.min(elapsed / counter.duration, 1);
      
      // Easing function for smooth animation
      const easeOut = 1 - Math.pow(1 - progress, 3);
      const currentValue = Math.floor(counter.startValue + (counter.targetValue - counter.startValue) * easeOut);
      
      element.textContent = this.formatNumber(currentValue);
      
      if (progress < 1) {
        requestAnimationFrame(animate);
      } else {
        counter.isAnimating = false;
      }
    };

    requestAnimationFrame(animate);
  }

  formatNumber(num) {
    if (num >= 1000000) {
      return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
      return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
  }

  setupProgressBars() {
    const progressBars = document.querySelectorAll('.progress-bar[data-progress]');
    
    progressBars.forEach(bar => {
      this.enhanceProgressBar(bar);
    });
  }

  enhanceProgressBar(bar) {
    const targetProgress = parseInt(bar.getAttribute('data-progress')) || 0;
    const duration = parseInt(bar.getAttribute('data-duration')) || 1500;
    
    // Store progress info
    this.progressBars.set(bar, {
      targetProgress,
      duration,
      startTime: null,
      isAnimating: false
    });

    // Initially set to 0
    bar.style.width = '0%';
    bar.setAttribute('aria-valuenow', '0');

    // Start animation when element comes into view
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting && !this.progressBars.get(bar).isAnimating) {
          this.animateProgressBar(bar);
        }
      });
    }, { threshold: 0.5 });

    observer.observe(bar);
  }

  animateProgressBar(bar) {
    const progress = this.progressBars.get(bar);
    if (!progress || progress.isAnimating) return;

    progress.isAnimating = true;
    progress.startTime = performance.now();

    const animate = (currentTime) => {
      const elapsed = currentTime - progress.startTime;
      const progressValue = Math.min(elapsed / progress.duration, 1);
      
      // Easing function
      const easeOut = 1 - Math.pow(1 - progressValue, 3);
      const currentProgress = Math.floor(progress.targetProgress * easeOut);
      
      bar.style.width = currentProgress + '%';
      bar.setAttribute('aria-valuenow', currentProgress);
      
      // Update text if present
      const progressText = bar.querySelector('.progress-text');
      if (progressText) {
        progressText.textContent = currentProgress + '%';
      }
      
      if (progressValue < 1) {
        requestAnimationFrame(animate);
      } else {
        progress.isAnimating = false;
      }
    };

    requestAnimationFrame(animate);
  }

  setupActivityFeed() {
    const existingFeed = document.querySelector('.activity-feed');
    if (existingFeed) {
      this.enhanceActivityFeed(existingFeed);
    } else if (this.isDashboardPage()) {
      this.createActivityFeed();
    }
  }

  enhanceActivityFeed(feed) {
    // Add real-time updates capability
    feed.setAttribute('data-last-update', Date.now());
    
    // Add smooth animations for new items
    this.setupActivityAnimations(feed);
  }

  createActivityFeed() {
    const container = document.getElementById('main-content');
    if (!container) return;

    const feedSection = document.createElement('div');
    feedSection.className = 'row mt-4';
    feedSection.innerHTML = `
      <div class="col-12">
        <div class="card">
          <div class="card-header d-flex justify-content-between align-items-center">
            <h5 class="card-title mb-0"><i class="fas fa-clock me-2"></i>Recent Activity</h5>
            <button class="btn btn-sm btn-outline-primary" id="refreshActivity">
              <i class="fas fa-sync-alt"></i> Refresh
            </button>
          </div>
          <div class="card-body p-0">
            <div class="activity-feed" id="activityFeed">
              ${this.getDefaultActivityItems()}
            </div>
          </div>
        </div>
      </div>
    `;

    container.appendChild(feedSection);
    
    // Setup refresh functionality
    const refreshButton = document.getElementById('refreshActivity');
    if (refreshButton) {
      refreshButton.addEventListener('click', () => {
        this.refreshActivityFeed();
      });
    }

    this.enhanceActivityFeed(document.getElementById('activityFeed'));
  }

  getDefaultActivityItems() {
    const activities = [
      { icon: 'user-plus', text: 'New user registered', time: '2 minutes ago', type: 'success' },
      { icon: 'database', text: 'Data generation completed', time: '15 minutes ago', type: 'info' },
      { icon: 'shield-alt', text: 'Security scan passed', time: '1 hour ago', type: 'success' },
      { icon: 'exclamation-triangle', text: 'Storage usage warning', time: '2 hours ago', type: 'warning' },
      { icon: 'chart-line', text: 'Weekly report generated', time: '3 hours ago', type: 'info' }
    ];

    return activities.map(activity => `
      <div class="activity-item">
        <div class="activity-icon activity-${activity.type}">
          <i class="fas fa-${activity.icon}"></i>
        </div>
        <div class="activity-content">
          <div class="activity-text">${activity.text}</div>
          <div class="activity-time">${activity.time}</div>
        </div>
      </div>
    `).join('');
  }

  setupActivityAnimations(feed) {
    // Smooth slide-in animation for new items
    const style = document.createElement('style');
    style.textContent = `
      .activity-item {
        display: flex;
        align-items: center;
        padding: 1rem;
        border-bottom: 1px solid var(--border-light);
        transition: all 0.3s ease;
        transform: translateX(0);
      }
      
      .activity-item:hover {
        background: var(--surface-hover);
      }
      
      .activity-item:last-child {
        border-bottom: none;
      }
      
      .activity-item.new {
        animation: slideInRight 0.5s ease-out;
        background: var(--primary-50);
      }
      
      .activity-icon {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-right: 1rem;
        font-size: 0.875rem;
      }
      
      .activity-success {
        background: var(--success-100);
        color: var(--success-700);
      }
      
      .activity-info {
        background: var(--primary-100);
        color: var(--primary-700);
      }
      
      .activity-warning {
        background: var(--warning-100);
        color: var(--warning-700);
      }
      
      .activity-danger {
        background: var(--danger-100);
        color: var(--danger-700);
      }
      
      .activity-content {
        flex: 1;
      }
      
      .activity-text {
        font-weight: 500;
        color: var(--text-primary);
        margin-bottom: 0.25rem;
      }
      
      .activity-time {
        font-size: 0.75rem;
        color: var(--text-muted);
      }
      
      @keyframes slideInRight {
        from {
          transform: translateX(100%);
          opacity: 0;
        }
        to {
          transform: translateX(0);
          opacity: 1;
        }
      }
    `;
    document.head.appendChild(style);
  }

  setupChartPlaceholders() {
    const chartContainers = document.querySelectorAll('.chart-container, [data-chart]');
    
    chartContainers.forEach(container => {
      this.createChartPlaceholder(container);
    });
  }

  createChartPlaceholder(container) {
    if (container.querySelector('.chart-placeholder')) return;

    const placeholder = document.createElement('div');
    placeholder.className = 'chart-placeholder';
    placeholder.innerHTML = `
      <div class="placeholder-content">
        <i class="fas fa-chart-bar fa-3x text-muted mb-3"></i>
        <h5 class="text-muted">Chart Ready</h5>
        <p class="text-muted small">Chart.js integration point</p>
        <button class="btn btn-primary btn-sm" onclick="window.dashboardManager.loadDemoChart(this)">
          Load Demo Chart
        </button>
      </div>
    `;

    // Add styles
    this.addChartPlaceholderStyles();
    
    container.appendChild(placeholder);
  }

  addChartPlaceholderStyles() {
    if (document.querySelector('#chart-placeholder-styles')) return;

    const style = document.createElement('style');
    style.id = 'chart-placeholder-styles';
    style.textContent = `
      .chart-placeholder {
        min-height: 300px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, var(--surface-light) 0%, var(--gray-50) 100%);
        border: 2px dashed var(--border-light);
        border-radius: var(--radius-lg);
        transition: all 0.3s ease;
      }
      
      .chart-placeholder:hover {
        border-color: var(--primary-300);
        background: linear-gradient(135deg, var(--primary-50) 0%, var(--gray-50) 100%);
      }
      
      .placeholder-content {
        text-align: center;
        padding: 2rem;
      }
      
      .chart-loading {
        min-height: 300px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: var(--surface-light);
        border-radius: var(--radius-lg);
      }
    `;
    document.head.appendChild(style);
  }

  loadDemoChart(button) {
    const container = button.closest('.chart-placeholder').parentElement;
    const placeholder = container.querySelector('.chart-placeholder');
    
    // Show loading state
    placeholder.innerHTML = `
      <div class="chart-loading">
        <div class="spinner-border text-primary" role="status">
          <span class="visually-hidden">Loading chart...</span>
        </div>
      </div>
    `;

    // Simulate chart loading
    setTimeout(() => {
      placeholder.innerHTML = `
        <div class="demo-chart">
          <canvas id="demoChart-${Date.now()}" width="400" height="200"></canvas>
          <div class="chart-info mt-2">
            <small class="text-muted">Demo chart loaded. Integrate Chart.js for real data visualization.</small>
          </div>
        </div>
      `;
      
      // You would integrate Chart.js here for real charts
      this.createSimpleBarChart(placeholder.querySelector('canvas'));
    }, 1500);
  }

  createSimpleBarChart(canvas) {
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;
    
    // Simple bar chart without Chart.js
    ctx.fillStyle = '#0ea5e9';
    const bars = [60, 80, 45, 90, 70, 55, 85];
    const barWidth = width / bars.length - 10;
    
    bars.forEach((value, index) => {
      const barHeight = (value / 100) * (height - 40);
      const x = index * (barWidth + 10) + 5;
      const y = height - barHeight - 20;
      
      ctx.fillRect(x, y, barWidth, barHeight);
      
      // Add value labels
      ctx.fillStyle = '#475569';
      ctx.font = '12px Inter';
      ctx.textAlign = 'center';
      ctx.fillText(value + '%', x + barWidth / 2, y - 5);
      ctx.fillStyle = '#0ea5e9';
    });
  }

  setupRefreshButton() {
    // Add refresh capability to existing refresh buttons
    const refreshButtons = document.querySelectorAll('[data-refresh], .refresh-btn');
    
    refreshButtons.forEach(button => {
      button.addEventListener('click', (e) => {
        e.preventDefault();
        this.refreshDashboard(button);
      });
    });
  }

  refreshDashboard(button) {
    const originalText = button.innerHTML;
    button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Refreshing...';
    button.disabled = true;

    // Simulate data refresh
    setTimeout(() => {
      this.updateDashboardData();
      button.innerHTML = originalText;
      button.disabled = false;
      
      // Show success notification
      if (window.modernTheme) {
        window.modernTheme.showToast('Dashboard data refreshed successfully', 'success');
      }
    }, 2000);
  }

  updateDashboardData() {
    // Update counters with new random values
    this.counters.forEach((counter, element) => {
      const variation = Math.floor(Math.random() * 20) - 10; // ±10% variation
      const newValue = Math.max(0, counter.targetValue + variation);
      element.setAttribute('data-counter', newValue);
      counter.targetValue = newValue;
      counter.isAnimating = false;
      this.animateCounter(element);
    });

    // Update progress bars
    this.progressBars.forEach((progress, element) => {
      const variation = Math.floor(Math.random() * 10) - 5; // ±5% variation
      const newProgress = Math.max(0, Math.min(100, progress.targetProgress + variation));
      element.setAttribute('data-progress', newProgress);
      progress.targetProgress = newProgress;
      progress.isAnimating = false;
      this.animateProgressBar(element);
    });
  }

  refreshActivityFeed() {
    const feed = document.getElementById('activityFeed');
    if (!feed) return;

    // Add a new random activity item
    const newActivities = [
      { icon: 'user', text: 'User profile updated', time: 'Just now', type: 'info' },
      { icon: 'file-alt', text: 'Report generated', time: 'Just now', type: 'success' },
      { icon: 'bell', text: 'System notification sent', time: 'Just now', type: 'info' },
      { icon: 'download', text: 'Data export completed', time: 'Just now', type: 'success' }
    ];

    const randomActivity = newActivities[Math.floor(Math.random() * newActivities.length)];
    
    const newItem = document.createElement('div');
    newItem.className = 'activity-item new';
    newItem.innerHTML = `
      <div class="activity-icon activity-${randomActivity.type}">
        <i class="fas fa-${randomActivity.icon}"></i>
      </div>
      <div class="activity-content">
        <div class="activity-text">${randomActivity.text}</div>
        <div class="activity-time">${randomActivity.time}</div>
      </div>
    `;

    feed.insertBefore(newItem, feed.firstChild);

    // Remove the 'new' class after animation
    setTimeout(() => {
      newItem.classList.remove('new');
    }, 500);

    // Limit to 10 items
    const items = feed.querySelectorAll('.activity-item');
    if (items.length > 10) {
      items[items.length - 1].remove();
    }
  }

  startRealTimeUpdates() {
    // Simulate real-time updates every 30 seconds
    setInterval(() => {
      if (document.visibilityState === 'visible' && this.isDashboardPage()) {
        // Randomly update some dashboard elements
        if (Math.random() > 0.7) {
          this.refreshActivityFeed();
        }
      }
    }, 30000);
  }

  createDemoStatusCards() {
    const container = document.getElementById('main-content');
    if (!container) return;

    const cardsSection = document.createElement('div');
    cardsSection.className = 'row mb-4';
    cardsSection.innerHTML = `
      <div class="col-md-3 mb-3">
        <div class="card status-card h-100">
          <div class="card-body text-center">
            <div class="status-icon text-primary mb-3">
              <i class="fas fa-users fa-2x"></i>
            </div>
            <h3 class="counter-value" data-counter="247">0</h3>
            <p class="text-muted mb-0">Total Users</p>
          </div>
        </div>
      </div>
      <div class="col-md-3 mb-3">
        <div class="card status-card h-100">
          <div class="card-body text-center">
            <div class="status-icon text-success mb-3">
              <i class="fas fa-database fa-2x"></i>
            </div>
            <h3 class="counter-value" data-counter="1847">0</h3>
            <p class="text-muted mb-0">Records Generated</p>
          </div>
        </div>
      </div>
      <div class="col-md-3 mb-3">
        <div class="card status-card h-100">
          <div class="card-body text-center">
            <div class="status-icon text-warning mb-3">
              <i class="fas fa-chart-line fa-2x"></i>
            </div>
            <h3 class="counter-value" data-counter="94">0</h3>
            <p class="text-muted mb-0">Active Projects</p>
          </div>
        </div>
      </div>
      <div class="col-md-3 mb-3">
        <div class="card status-card h-100">
          <div class="card-body text-center">
            <div class="status-icon text-info mb-3">
              <i class="fas fa-clock fa-2x"></i>
            </div>
            <h3 class="counter-value" data-counter="99.8">0</h3>
            <p class="text-muted mb-0">Uptime %</p>
          </div>
        </div>
      </div>
    `;

    // Insert at the beginning of main content (after breadcrumbs if present)
    const breadcrumb = container.querySelector('.breadcrumb-nav');
    if (breadcrumb) {
      container.insertBefore(cardsSection, breadcrumb.nextSibling);
    } else {
      container.insertBefore(cardsSection, container.firstChild);
    }

    // Setup the new cards
    this.setupStatusCards();
  }

  isDashboardPage() {
    const path = window.location.pathname;
    return path.includes('dashboard');
  }

  // Public methods for external use
  showCardLoading(card) {
    const loading = card.querySelector('.card-loading');
    if (loading) {
      loading.classList.remove('d-none');
    }
  }

  hideCardLoading(card) {
    const loading = card.querySelector('.card-loading');
    if (loading) {
      loading.classList.add('d-none');
    }
  }

  updateCounter(element, newValue) {
    const counter = this.counters.get(element);
    if (counter) {
      counter.targetValue = newValue;
      counter.isAnimating = false;
      element.setAttribute('data-counter', newValue);
      this.animateCounter(element);
    }
  }

  updateProgressBar(element, newProgress) {
    const progress = this.progressBars.get(element);
    if (progress) {
      progress.targetProgress = newProgress;
      progress.isAnimating = false;
      element.setAttribute('data-progress', newProgress);
      this.animateProgressBar(element);
    }
  }
}

// Initialize dashboard manager
document.addEventListener('DOMContentLoaded', () => {
  window.dashboardManager = new DashboardManager();
});

// Export for use in other scripts
window.DashboardManager = DashboardManager;