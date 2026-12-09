import { useCallback, useEffect, useState } from 'react';
import {
  BedDouble,
  Car,
  Clock,
  Fuel,
  RefreshCw,
  Utensils,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import {
  Badge,
  Button,
  DateInput,
  Heading,
  Icon,
  Skeleton,
  StatCardSkeleton,
  Surface,
  Text,
} from '../components/atoms';
import { FormField, SearchableSelect, StatCard } from '../components/molecules';
import { useToast } from '../context/ToastContext';
import { usePersistedState } from '../hooks/usePersistedState';
import { VEHICLE_TYPE_LABELS, formatKm, formatTime, getStatusBadgeVariant } from '../utils/format';

export function DashboardPage({ onNavigate }) {
  const toast = useToast();
  const [filters, setFilters] = usePersistedState('dashboard_filters', {
    site_id: '',
    start_date: '',
    end_date: '',
  });
  const [sites, setSites] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/masters/sites', { params: { page_size: 100 } })
      .then((res) =>
        setSites((res.items || []).map((s) => ({ value: s.id, label: s.name, description: s.code })))
      )
      .catch((err) => toast.error(err.message || 'Failed to load site list.'));
  }, [toast]);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiRequest('/analytics/overview', { params: filters });
      setAnalytics(data);
    } catch (err) {
      setAnalytics(null);
      toast.error(err.message || 'Failed to load CampFlow analytics.');
    } finally {
      setLoading(false);
    }
  }, [filters, toast]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const kpis = analytics?.kpis || {};
  const blocks = analytics?.occupancy_by_block || [];
  const mealsBySlot = analytics?.meals_by_slot || [];
  const mealsByLoc = analytics?.meals_by_location || [];
  const maxSlot = Math.max(...mealsBySlot.map((m) => m.boxes), 1);
  const fleet = analytics?.fleet_status || [];
  const arrivals = analytics?.upcoming_arrivals || [];
  const trips = analytics?.active_trips || [];

  return (
    <div className="flex flex-col gap-6">
      {/* Filter Bar */}
      <Surface
        elevation="sm"
        className="p-4 sm:p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end relative z-20"
      >
        <FormField label="Mining Site">
          <SearchableSelect
            options={sites}
            value={filters.site_id}
            onChange={(val) => setFilters((p) => ({ ...p, site_id: val }))}
            placeholder="All Sites"
          />
        </FormField>
        <FormField label="From Date">
          <DateInput
            value={filters.start_date}
            onChange={(e) => setFilters((p) => ({ ...p, start_date: e.target.value }))}
          />
        </FormField>
        <FormField label="To Date">
          <DateInput
            value={filters.end_date}
            onChange={(e) => setFilters((p) => ({ ...p, end_date: e.target.value }))}
          />
        </FormField>
        <div className="flex items-center gap-2">
          <Button
            variant="white"
            fullWidth
            onClick={() => setFilters({ site_id: '', start_date: '', end_date: '' })}
          >
            Reset
          </Button>
          <Button variant="primary" size="icon" onClick={loadAnalytics} aria-label="Refresh analytics">
            <Icon as={RefreshCw} size="sm" />
          </Button>
        </div>
      </Surface>

      {/* 4 Symmetrical KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
        {loading ? (
          <>
            <StatCardSkeleton />
            <StatCardSkeleton />
            <StatCardSkeleton />
            <StatCardSkeleton />
          </>
        ) : (
          <>
            <StatCard
              label="Mess Bed Occupancy"
              value={`${kpis.occupied_beds || 0} / ${kpis.total_beds || 0}`}
              delta={`${kpis.occupancy_pct || 0}% full • ${kpis.available_beds || 0} beds free`}
              deltaVariant={(kpis.occupancy_pct || 0) >= 85 ? 'danger' : 'blue'}
              icon={BedDouble}
              iconTone="text-brand"
            />
            <StatCard
              label="Meal Boxes Booked"
              value={`${kpis.total_meal_boxes || 0} Boxes`}
              delta={`Today: ${kpis.today_meal_boxes || 0} • S1: ${kpis.shift1_boxes || 0} / S2: ${kpis.shift2_boxes || 0}`}
              deltaVariant="sky"
              icon={Utensils}
              iconTone="text-sky"
            />
            <StatCard
              label="Light Vehicle (LV) Fleet"
              value={`${kpis.lv_available || 0} / ${kpis.lv_total || 0} Ready`}
              delta={`${kpis.lv_in_use || 0} on trip • ${kpis.lv_maintenance || 0} maint • ${formatKm(kpis.total_distance_km)}`}
              deltaVariant={(kpis.lv_available || 0) === 0 ? 'danger' : 'blue'}
              icon={Car}
              iconTone="text-brand"
            />
            <StatCard
              label="Pending Requests"
              value={String(kpis.total_pending || 0)}
              delta={`Mess: ${kpis.pending_mess || 0} • LV: ${kpis.pending_lv || 0} • Meals: ${kpis.pending_meals || 0}`}
              deltaVariant={(kpis.total_pending || 0) > 0 ? 'sky' : 'blue'}
              icon={Clock}
              iconTone="text-sky"
            />
          </>
        )}
      </div>

      {/* Mess Occupancy by Block */}
      <Surface elevation="sm" className="p-4 sm:p-6 flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <Heading as="h2" size="lg">
              Mess Occupancy by Camp Block
            </Heading>
            <Text size="sm" tone="muted">
              Live bed availability across Staff, Operator Crew, and Visitor blocks
            </Text>
          </div>
          <Button variant="white" size="sm" onClick={() => onNavigate?.('mess')}>
            Manage Mess Bookings
          </Button>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {blocks.map((b) => (
              <div key={b.block_id} className="bg-canvas p-4 flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <Text as="span" size="md" weight="bold" tone="primary">
                    {b.block_code}
                  </Text>
                  <Badge variant={b.available_beds > 0 ? 'blue' : 'danger'}>
                    {b.available_beds} beds free
                  </Badge>
                </div>
                <Text as="div" size="sm" tone="secondary" className="truncate">
                  {b.block_name}
                </Text>
                <div className="flex items-baseline justify-between mt-1">
                  <Text as="span" size="lg" weight="bold" tone="brand">
                    {b.occupied_beds} / {b.total_beds} Beds
                  </Text>
                  <Text as="span" size="sm" tone="muted">
                    {b.room_count} rooms
                  </Text>
                </div>
                <div className="w-full h-2 bg-muted-bg">
                  <div
                    className={`h-full ${b.occupancy_pct >= 85 ? 'bg-danger' : 'bg-sky'}`}
                    style={{ width: `${b.occupancy_pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </Surface>

      {/* Middle Row: Catering Breakdown & Light Vehicle Fleet */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Surface elevation="sm" className="p-4 sm:p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <Heading as="h2" size="lg">
                Meal Boxes by Slot &amp; Drop Point
              </Heading>
              <Text size="sm" tone="muted">
                Distribution across Breakfast, Lunch, Dinner, and Night Supper
              </Text>
            </div>
            <Button variant="white" size="sm" onClick={() => onNavigate?.('catering')}>
              Kitchen Sheet
            </Button>
          </div>
          {loading ? (
            <Skeleton className="h-44 w-full" />
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-2.5">
                {mealsBySlot.map((s) => {
                  const pct = Math.max(4, Math.round((s.boxes / maxSlot) * 100));
                  return (
                    <div key={s.slot} className="flex flex-col gap-1">
                      <div className="flex items-center justify-between text-[12px]">
                        <span className="font-bold text-ink">{s.slot}</span>
                        <span className="font-bold text-brand">{s.boxes} boxes</span>
                      </div>
                      <div className="w-full h-2.5 bg-canvas">
                        <div className="h-full bg-brand" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>

              {mealsByLoc.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2">
                  {mealsByLoc.map((l) => (
                    <div
                      key={l.location}
                      className="bg-canvas px-3 py-2 flex items-center justify-between gap-2"
                    >
                      <span className="text-[12px] font-bold text-ink truncate">{l.location}</span>
                      <Badge variant="sky">{l.boxes} box</Badge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </Surface>

        <Surface elevation="sm" className="p-4 sm:p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <Heading as="h2" size="lg">
                Live Light Vehicle (LV) Fleet
              </Heading>
              <Text size="sm" tone="muted">
                Real-time availability, odometer, and fuel status
              </Text>
            </div>
            <Button variant="white" size="sm" onClick={() => onNavigate?.('vehicles')}>
              LV Dispatch
            </Button>
          </div>
          {loading ? (
            <Skeleton className="h-44 w-full" />
          ) : (
            <div className="flex flex-col gap-2.5">
              {fleet.map((v) => (
                <div
                  key={v.id}
                  className="bg-canvas px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="font-bold text-ink text-[14px]">
                      {v.unit_code} &bull; {v.brand_model}{' '}
                      <span className="text-ink-muted font-normal">({v.plate_number})</span>
                    </div>
                    <div className="text-[12px] text-ink-muted flex items-center gap-3 mt-0.5">
                      <span>{VEHICLE_TYPE_LABELS[v.vehicle_type] || v.vehicle_type}</span>
                      <span>{formatKm(v.current_odometer)}</span>
                      <span className="inline-flex items-center gap-1">
                        <Icon as={Fuel} size={12} /> {v.fuel_level_pct}%
                      </span>
                    </div>
                  </div>
                  <Badge variant={getStatusBadgeVariant(v.status)}>{v.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Surface>
      </div>

      {/* Bottom Row: Upcoming Arrivals & Active LV Trips */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Surface elevation="sm" className="p-4 sm:p-6 flex flex-col gap-3">
          <Heading as="h2" size="lg">
            Upcoming &amp; Active Mess Stays
          </Heading>
          {loading ? (
            <Skeleton className="h-32 w-full" />
          ) : arrivals.length === 0 ? (
            <div className="bg-canvas p-5 text-center text-[14px] text-ink-muted">
              No active or upcoming mess stays.
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {arrivals.map((a) => (
                <div key={a.id} className="bg-canvas px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-bold text-ink text-[14px] truncate">
                      {a.employee_name} <span className="text-brand">({a.booking_number})</span>
                    </div>
                    <div className="text-[12px] text-ink-muted">
                      In: {a.arrival_date} {formatTime(a.arrival_time)} &bull; Out: {a.checkout_date} &bull; Room:{' '}
                      <strong>{a.room_number}</strong>
                    </div>
                  </div>
                  <Badge variant={getStatusBadgeVariant(a.status)}>{a.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Surface>

        <Surface elevation="sm" className="p-4 sm:p-6 flex flex-col gap-3">
          <Heading as="h2" size="lg">
            Active &amp; Pending LV Trips
          </Heading>
          {loading ? (
            <Skeleton className="h-32 w-full" />
          ) : trips.length === 0 ? (
            <div className="bg-canvas p-5 text-center text-[14px] text-ink-muted">
              No active or pending Light Vehicle trips.
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {trips.map((t) => (
                <div key={t.id} className="bg-canvas px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-bold text-ink text-[14px] truncate">
                      {t.vehicle_code} — {t.destination}
                    </div>
                    <div className="text-[12px] text-ink-muted">
                      {t.booking_number} &bull; {t.usage_date} {formatTime(t.start_time)} &bull; Driver: {t.driver_name}
                    </div>
                  </div>
                  <Badge variant={getStatusBadgeVariant(t.status)}>{t.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Surface>
      </div>
    </div>
  );
}
