<template>
  <div class="backlog">
    <div class="page-header">
      <h2>{{ t('backlog.title') }}</h2>
      <p>{{ t('backlog.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card danger">
          <div class="stat-label">{{ t('backlog.stats.highPriority') }}</div>
          <div class="stat-value">{{ highCount }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('backlog.stats.mediumPriority') }}</div>
          <div class="stat-value">{{ mediumCount }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('backlog.stats.lowPriority') }}</div>
          <div class="stat-value">{{ lowCount }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('backlog.stats.totalItems') }}</div>
          <div class="stat-value">{{ backlogItems.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('dashboard.inventoryShortages.title') }}</h3>
        </div>
        <div v-if="backlogItems.length === 0" class="no-backlog">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor" class="success-icon">
            <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd" />
          </svg>
          <p class="no-backlog-text">{{ t('dashboard.inventoryShortages.noShortages') }}</p>
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('dashboard.inventoryShortages.orderId') }}</th>
                <th>{{ t('dashboard.inventoryShortages.sku') }}</th>
                <th>{{ t('dashboard.inventoryShortages.itemName') }}</th>
                <th>{{ t('dashboard.inventoryShortages.quantityNeeded') }}</th>
                <th>{{ t('dashboard.inventoryShortages.quantityAvailable') }}</th>
                <th>{{ t('dashboard.inventoryShortages.shortage') }}</th>
                <th>{{ t('dashboard.inventoryShortages.daysDelayed') }}</th>
                <th>{{ t('dashboard.inventoryShortages.priority') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in backlogItems" :key="item.id">
                <td><strong>{{ item.order_id }}</strong></td>
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ translateProductName(item.item_name) }}</td>
                <td>{{ item.quantity_needed }}</td>
                <td>{{ item.quantity_available }}</td>
                <td>
                  <span class="badge danger">
                    {{ getShortage(item) }} {{ t('dashboard.inventoryShortages.unitsShort') }}
                  </span>
                </td>
                <td>
                  <span :class="['days-delayed', item.days_delayed > 7 ? 'delay-high' : 'delay-medium']">
                    {{ item.days_delayed }} {{ t('dashboard.inventoryShortages.days') }}
                  </span>
                </td>
                <td>
                  <span :class="['badge', normalizePriority(item.priority)]">
                    {{ translatePriority(item.priority) }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch, computed } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'Backlog',
  setup() {
    const { t, translateProductName } = useI18n()
    const { selectedLocation, selectedCategory, getCurrentFilters } = useFilters()

    const loading = ref(true)
    const error = ref(null)
    // Already filtered by warehouse/category on the server
    const backlogItems = ref([])

    // Incremented per request so a slow, outdated response cannot overwrite a newer one
    let requestId = 0

    const loadBacklog = async () => {
      const currentRequest = ++requestId
      loading.value = true
      error.value = null
      try {
        const result = await api.getBacklog(getCurrentFilters())
        if (currentRequest !== requestId) return
        backlogItems.value = result
      } catch (err) {
        if (currentRequest !== requestId) return
        error.value = t('backlog.loadError') + err.message
        console.error('Failed to load backlog', err)
      } finally {
        // Only the latest request may clear the loading flag
        if (currentRequest === requestId) loading.value = false
      }
    }

    // Priority casing varies in the data, so compare lowercase
    const normalizePriority = (priority) => String(priority || '').toLowerCase()

    // Single pass over the list instead of three filters per render
    const priorityCounts = computed(() => {
      const counts = { high: 0, medium: 0, low: 0 }
      for (const item of backlogItems.value) {
        const key = normalizePriority(item.priority)
        if (key in counts) counts[key]++
      }
      return counts
    })
    const highCount = computed(() => priorityCounts.value.high)
    const mediumCount = computed(() => priorityCounts.value.medium)
    const lowCount = computed(() => priorityCounts.value.low)

    // Absolute value, same as the Dashboard shortages table
    const getShortage = (item) => Math.abs(item.quantity_needed - item.quantity_available)

    const translatePriority = (priority) => {
      const key = normalizePriority(priority)
      return ['high', 'medium', 'low'].includes(key) ? t(`priority.${key}`) : priority
    }

    // Backlog has no time or status dimension: only location and category apply
    watch([selectedLocation, selectedCategory], loadBacklog)
    onMounted(loadBacklog)

    return {
      t,
      translateProductName,
      translatePriority,
      normalizePriority,
      loading,
      error,
      backlogItems,
      highCount,
      mediumCount,
      lowCount,
      getShortage
    }
  }
}
</script>

<style scoped>
.no-backlog {
  padding: 3rem;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
}

.success-icon {
  width: 48px;
  height: 48px;
  color: #10b981;
}

.no-backlog-text {
  font-size: 1.125rem;
  color: #10b981;
  font-weight: 600;
  margin: 0;
}

.days-delayed {
  font-weight: 600;
}

/* More than 7 days late is red, otherwise amber */
.delay-high {
  color: #ef4444;
}

.delay-medium {
  color: #f59e0b;
}
</style>
