<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'

const { t, currentCurrency, currentLocale } = useI18n()
const { selectedPeriod, selectedLocation, selectedCategory, selectedStatus, getCurrentFilters } = useFilters()

const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))
const money = (v) => `${currencySymbol.value}${Number(v || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`

const budget = ref(20000)
const rows = ref([]) // recommended items, each with local `selected` and `qty`
const loading = ref(true)
const error = ref(null)
const submitting = ref(false)
const submitError = ref(null)
const confirmation = ref(null)

// Only the latest request may write state (slider and filters can fire overlapping fetches)
let requestId = 0
let debounceTimer = null

const loadData = async () => {
  const id = ++requestId
  loading.value = true
  error.value = null
  try {
    const data = await api.getRestockingRecommendations(budget.value, getCurrentFilters())
    if (id !== requestId) return
    rows.value = data.items.map(item => ({ ...item, selected: true, qty: item.recommended_quantity }))
  } catch (err) {
    if (id !== requestId) return
    error.value = t('restocking.loadError') + ': ' + (err.response?.data?.detail || err.message)
  } finally {
    if (id === requestId) loading.value = false
  }
}

// Debounce so dragging the slider does not fire one request per step
const scheduleLoad = () => {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(loadData, 250)
}

watch(budget, scheduleLoad)
watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], scheduleLoad)
onMounted(loadData)
onBeforeUnmount(() => clearTimeout(debounceTimer))

// Keep quantity within [1, shortfall]; ignore non-numeric input
const clampQty = (row) => {
  const n = Math.floor(Number(row.qty))
  row.qty = Number.isFinite(n) ? Math.min(Math.max(n, 1), row.shortfall) : 1
}

const lineCost = (row) => row.qty * row.unit_cost
const selectedRows = computed(() => rows.value.filter(r => r.selected))
const selectedTotal = computed(() => selectedRows.value.reduce((sum, r) => sum + lineCost(r), 0))
const remaining = computed(() => budget.value - selectedTotal.value)
const overBudget = computed(() => selectedTotal.value > budget.value)
// An order arrives when its slowest item does: lead time = max over selected items
const leadTime = computed(() => selectedRows.value.reduce((m, r) => Math.max(m, r.lead_time_days), 0))
const canSubmit = computed(() => selectedRows.value.length > 0 && !overBudget.value && !submitting.value)

const formatDate = (s) => {
  const d = new Date(s)
  if (isNaN(d.getTime())) return s
  return d.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', { year: 'numeric', month: 'short', day: 'numeric' })
}

const placeOrder = async () => {
  if (!canSubmit.value) return
  submitting.value = true
  submitError.value = null
  confirmation.value = null
  try {
    const order = await api.createRestockingOrder({
      budget: budget.value,
      items: selectedRows.value.map(r => ({ sku: r.sku, quantity: r.qty }))
    })
    confirmation.value = t('restocking.orderPlaced', {
      orderNumber: order.order_number,
      date: formatDate(order.expected_delivery)
    })
    await loadData()
  } catch (err) {
    submitError.value = err.response?.data?.detail || t('restocking.orderError') + ': ' + err.message
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card budget-card">
      <label class="budget-label" for="budget-range">
        {{ t('restocking.budget') }}: <strong>{{ money(budget) }}</strong>
      </label>
      <input id="budget-range" v-model.number="budget" type="range" min="0" max="50000" step="500" class="budget-range" />
    </div>

    <div v-if="confirmation" class="notice notice-success">{{ confirmation }}</div>
    <div v-if="submitError" class="notice notice-error">{{ submitError }}</div>

    <div v-if="loading && rows.length === 0" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ money(selectedTotal) }}</div>
        </div>
        <div :class="['stat-card', overBudget ? 'danger' : 'success']">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.leadTime') }}</div>
          <div class="stat-value">{{ t('restocking.days', { count: leadTime }) }}</div>
        </div>
      </div>

      <div v-if="overBudget" class="notice notice-warning">{{ t('restocking.overBudget') }}</div>

      <div class="card">
        <div v-if="rows.length === 0" class="empty">{{ t('restocking.noItems') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.select') }}</th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.name') }}</th>
                <th>{{ t('restocking.table.supplier') }}</th>
                <th class="num">{{ t('restocking.table.onHand') }}</th>
                <th class="num">{{ t('restocking.table.forecast') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
                <th class="num">{{ t('restocking.table.lineCost') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.sku" :class="{ muted: !row.selected }">
                <td><input v-model="row.selected" type="checkbox" :aria-label="row.sku" /></td>
                <td><strong>{{ row.sku }}</strong></td>
                <td>{{ row.name }}</td>
                <td>{{ row.supplier_name }}</td>
                <td class="num">{{ row.quantity_on_hand }}</td>
                <td class="num">{{ row.forecasted_demand }}</td>
                <td class="num">
                  <input
                    v-model.number="row.qty"
                    type="number"
                    min="1"
                    :max="row.shortfall"
                    class="qty-input"
                    @change="clampQty(row)"
                  />
                </td>
                <td class="num">{{ money(row.unit_cost) }}</td>
                <td class="num">{{ row.lead_time_days }}</td>
                <td class="num"><strong>{{ money(lineCost(row)) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="actions">
          <button type="button" class="place-order" :disabled="!canSubmit" @click="placeOrder">
            {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.budget-card { display: flex; flex-direction: column; gap: 0.75rem; }
.budget-label { color: #0f172a; font-size: 0.938rem; }
.budget-range { width: 100%; accent-color: #0f172a; }
.num { text-align: right; }
.muted { color: #94a3b8; }
.qty-input { width: 5rem; padding: 0.25rem 0.5rem; border: 1px solid #e2e8f0; border-radius: 6px; text-align: right; }
.empty { color: #64748b; padding: 1.5rem; text-align: center; }
.actions { display: flex; justify-content: flex-end; margin-top: 1rem; }
.place-order { background: #0f172a; color: white; border: none; border-radius: 8px; padding: 0.625rem 1.25rem; font-weight: 600; cursor: pointer; }
.place-order:hover:not(:disabled) { background: #1e293b; }
.place-order:disabled { background: #cbd5e1; cursor: not-allowed; }
.notice { padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1.25rem; border: 1px solid; font-size: 0.875rem; }
.notice-success { background: #ecfdf5; border-color: #a7f3d0; color: #065f46; }
.notice-error { background: #fef2f2; border-color: #fecaca; color: #991b1b; }
.notice-warning { background: #fffbeb; border-color: #fde68a; color: #92400e; }
</style>
