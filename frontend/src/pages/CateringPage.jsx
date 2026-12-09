import { useCallback, useEffect, useMemo, useState } from 'react';
import { Check, Download, Plus, Truck, Utensils, X, XCircle } from 'lucide-react';
import { apiRequest, downloadFile } from '../api/client';
import {
  Badge,
  Button,
  DateInput,
  Heading,
  Icon,
  NumberInput,
  Surface,
  Text,
  TextInput,
  TimeInput,
} from '../components/atoms';
import { FormField, Pagination, SearchInput, SearchableSelect } from '../components/molecules';
import { DataTable } from '../components/organisms';
import { useAuth } from '../context/AuthContext';
import { useConfirm } from '../context/ConfirmContext';
import { useToast } from '../context/ToastContext';
import { useDebounce } from '../hooks/useDebounce';
import { usePaginatedQuery } from '../hooks/usePaginatedQuery';
import {
  MEAL_SLOT_OPTIONS,
  MENU_TYPE_LABELS,
  MENU_TYPE_OPTIONS,
  SHIFT_OPTIONS,
  formatTime,
  getStatusBadgeVariant,
  nowTimeISO,
  todayISO,
} from '../utils/format';

export function CateringPage({ initialSearch = '', searchNonce = 0 }) {
  const { user, hasPermission } = useAuth();
  const confirm = useConfirm();
  const toast = useToast();

  const canViewAll = hasPermission('catering:view_all') || hasPermission('catering:manage');
  const canManage = hasPermission('catering:manage');
  const canBook = hasPermission('catering:book') || canManage;

  const [scope, setScope] = useState(canViewAll ? 'all' : 'mine');
  const [search, setSearch] = useState(initialSearch);
  const [filterDate, setFilterDate] = useState(todayISO());
  const [filterShift, setFilterShift] = useState('');
  const [filterSlot, setFilterSlot] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [showForm, setShowForm] = useState(!canViewAll && canBook);
  const debouncedSearch = useDebounce(search, 300);

  useEffect(() => {
    if (searchNonce > 0 && initialSearch) {
      setSearch(initialSearch);
      setFilterDate('');
    }
  }, [initialSearch, searchNonce]);

  const [cateringPoints, setCateringPoints] = useState([]);
  const [users, setUsers] = useState([]);
  const [kitchenSummary, setKitchenSummary] = useState(null);

  useEffect(() => {
    apiRequest('/masters/catering-points', { params: { page_size: 100 } })
      .then((res) => setCateringPoints(res.items || []))
      .catch((err) => toast.error(err.message || 'Failed to load catering drop points.'));
    if (canManage) {
      apiRequest('/users', { params: { page_size: 100 } })
        .then((res) => setUsers(res.items || []))
        .catch((err) => toast.error(err.message || 'Failed to load employees list.'));
    }
  }, [canManage, toast]);

  const loadKitchenSummary = useCallback(() => {
    if (!canViewAll) return;
    apiRequest('/catering/kitchen-summary', { params: { meal_date: filterDate || todayISO() } })
      .then(setKitchenSummary)
      .catch((err) => toast.error(err.message || 'Failed to load kitchen summary.'));
  }, [canViewAll, filterDate, toast]);

  useEffect(() => {
    loadKitchenSummary();
  }, [loadKitchenSummary]);

  const queryParams = useMemo(
    () => ({
      scope,
      search: debouncedSearch || undefined,
      meal_date: filterDate || undefined,
      shift: filterShift || undefined,
      meal_slot: filterSlot || undefined,
      status: filterStatus || undefined,
    }),
    [scope, debouncedSearch, filterDate, filterShift, filterSlot, filterStatus]
  );

  const { items, total, page, pageSize, totalPages, setPage, loading, refetch } = usePaginatedQuery(
    '/catering',
    { params: queryParams, pageSize: 10 }
  );

  const [form, setForm] = useState({
    employee_id: '',
    meal_date: todayISO(),
    booking_time: nowTimeISO(),
    shift: 'SHIFT_1',
    meal_slot: 'LUNCH',
    menu_type: 'REGULAR',
    quantity: '1',
    catering_point_id: '',
    delivery_location: '',
    notes: '',
  });
  const [submitting, setSubmitting] = useState(false);

  // Auto-select first catering point
  useEffect(() => {
    if (cateringPoints.length > 0 && !form.catering_point_id) {
      setForm((p) => ({
        ...p,
        catering_point_id: cateringPoints[0].id,
        delivery_location: cateringPoints[0].name,
      }));
    }
  }, [cateringPoints, form.catering_point_id]);

  const handlePointChange = (cpId) => {
    const cp = cateringPoints.find((c) => c.id === cpId);
    setForm((p) => ({
      ...p,
      catering_point_id: cpId,
      delivery_location: cp ? cp.name : p.delivery_location,
    }));
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.catering_point_id && !form.delivery_location.trim()) {
      toast.warning('Please select a Catering Drop Point or enter a Delivery Location.');
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest('/catering', {
        method: 'POST',
        body: {
          employee_id: canManage && form.employee_id ? form.employee_id : null,
          meal_date: form.meal_date,
          booking_time: form.booking_time || nowTimeISO(),
          shift: form.shift,
          meal_slot: form.meal_slot,
          menu_type: form.menu_type,
          quantity: Math.max(1, Number(form.quantity || 1)),
          catering_point_id: form.catering_point_id || null,
          delivery_location: form.delivery_location.trim() || null,
          notes: form.notes || null,
        },
      });
      toast.success(
        `Meal box order ${created.order_number} (${created.quantity} box) booked for ${created.shift} ${created.meal_slot}.`
      );
      setShowForm(false);
      setForm((p) => ({ ...p, booking_time: nowTimeISO(), quantity: '1', notes: '' }));
      refetch();
      loadKitchenSummary();
    } catch (err) {
      toast.error(err.message || 'Failed to book meal box.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (row, nextStatus, label, variant = 'primary') => {
    const ok = await confirm({
      title: `${label} — ${row.order_number}?`,
      message: `Update meal order for ${row.employee_name} (${row.quantity}x ${row.meal_slot}) to ${nextStatus}?`,
      confirmLabel: label,
      variant,
    });
    if (!ok) return;
    try {
      await apiRequest(`/catering/${row.id}/status`, {
        method: 'PATCH',
        body: { status: nextStatus },
      });
      toast.success(`Order ${row.order_number} marked as ${nextStatus}.`);
      refetch();
      loadKitchenSummary();
    } catch (err) {
      toast.error(err.message || 'Failed to update meal order status.');
    }
  };

  const handleExportCsv = async () => {
    try {
      await downloadFile(
        '/catering/export',
        {
          meal_date: filterDate || undefined,
          shift: filterShift || undefined,
          status: filterStatus || undefined,
        },
        `kitchen_sheet_${filterDate || 'all'}.csv`
      );
      toast.success('Kitchen meal sheet CSV downloaded.');
    } catch (err) {
      toast.error(err.message || 'Failed to export kitchen sheet.');
    }
  };

  const cpOpts = cateringPoints.map((c) => ({
    value: c.id,
    label: `${c.code} — ${c.name}`,
    description: c.description || c.site_name,
  }));
  const userOpts = users.map((u) => ({
    value: u.id,
    label: `${u.full_name} (${u.employee_code})`,
    description: u.department_name || u.email,
  }));

  const columns = [
    {
      key: 'order_number',
      label: 'Order # / Date & Time',
      render: (_, r) => (
        <div>
          <div className="font-bold text-brand">{r.order_number}</div>
          <div className="text-[12px] text-ink-muted">
            {r.meal_date} &bull; {formatTime(r.booking_time)}
          </div>
        </div>
      ),
    },
    {
      key: 'employee_name',
      label: 'Employee / Crew Lead',
      render: (_, r) => (
        <div>
          <div className="font-bold text-ink">{r.employee_name}</div>
          <div className="text-[12px] text-ink-muted">
            {r.employee_code} {r.department_name ? `• ${r.department_name}` : ''}
          </div>
        </div>
      ),
    },
    {
      key: 'shift',
      label: 'Shift & Meal Slot',
      render: (_, r) => (
        <div className="flex flex-col gap-1 items-start">
          <Badge variant="sky">{r.shift}</Badge>
          <span className="text-[12px] font-bold text-ink">{r.meal_slot}</span>
        </div>
      ),
    },
    {
      key: 'menu_type',
      label: 'Menu & Qty',
      render: (_, r) => (
        <div>
          <div className="font-bold text-brand">{r.quantity} Box(es)</div>
          <div className="text-[12px] text-ink-muted">{MENU_TYPE_LABELS[r.menu_type] || r.menu_type}</div>
        </div>
      ),
    },
    {
      key: 'delivery_location',
      label: 'Delivery Drop Point',
      render: (_, r) => (
        <div className="max-w-[200px]">
          <div className="font-bold text-ink truncate">{r.delivery_location}</div>
          <div className="text-[12px] text-ink-muted truncate">{r.notes || '-'}</div>
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (v) => <Badge variant={getStatusBadgeVariant(v)}>{v}</Badge>,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (_, r) => (
        <div className="flex flex-wrap items-center gap-1.5">
          {canManage && r.status === 'BOOKED' && (
            <Button
              variant="primary"
              size="sm"
              leftIcon={<Icon as={Check} size={13} />}
              onClick={() => handleStatusChange(r, 'CONFIRMED', 'Confirm Order', 'primary')}
            >
              Confirm
            </Button>
          )}
          {canManage && ['BOOKED', 'CONFIRMED'].includes(r.status) && (
            <Button
              variant="sky"
              size="sm"
              leftIcon={<Icon as={Truck} size={13} />}
              onClick={() => handleStatusChange(r, 'DELIVERED', 'Mark Delivered', 'primary')}
            >
              Delivered
            </Button>
          )}
          {['BOOKED', 'CONFIRMED'].includes(r.status) &&
            (canManage || r.employee_id === user?.id) && (
              <Button
                variant="ghost"
                size="sm"
                className="text-danger"
                leftIcon={<Icon as={XCircle} size={13} />}
                onClick={() => handleStatusChange(r, 'CANCELLED', 'Cancel Order', 'danger')}
              >
                Cancel
              </Button>
            )}
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      {canViewAll && (
        <div className="flex flex-wrap gap-2">
          <Button variant={scope === 'all' ? 'primary' : 'white'} size="sm" onClick={() => setScope('all')}>
            All Site Meal Orders
          </Button>
          <Button variant={scope === 'mine' ? 'primary' : 'white'} size="sm" onClick={() => setScope('mine')}>
            My Meal Box Orders
          </Button>
        </div>
      )}

      {/* Daily Kitchen Prep Summary for Camp/Catering Officers */}
      {canViewAll && kitchenSummary && (
        <Surface elevation="sm" className="p-4 sm:p-5 flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <Heading as="h2" size="lg">
                Kitchen Prep Sheet — {kitchenSummary.meal_date}
              </Heading>
              <Text size="sm" tone="muted">
                Live total boxes to prepare across Shift 1, Shift 2, menu types, and field drop points
              </Text>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="blue">{kitchenSummary.total_boxes} Total Boxes</Badge>
              <Button
                variant="white"
                size="sm"
                leftIcon={<Icon as={Download} size={14} />}
                onClick={handleExportCsv}
              >
                Export Kitchen CSV
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="bg-canvas p-3 flex flex-col gap-1.5">
              <Text as="div" size="sm" weight="bold" tone="muted" className="uppercase">
                By Shift &amp; Slot
              </Text>
              <div className="flex flex-wrap gap-1.5">
                {(kitchenSummary.by_shift || []).map((s) => (
                  <Badge key={s.shift} variant="sky">
                    {s.shift}: {s.boxes}
                  </Badge>
                ))}
                {(kitchenSummary.by_slot || []).map((s) => (
                  <Badge key={s.meal_slot} variant="blue">
                    {s.meal_slot}: {s.boxes}
                  </Badge>
                ))}
              </div>
            </div>

            <div className="bg-canvas p-3 flex flex-col gap-1.5">
              <Text as="div" size="sm" weight="bold" tone="muted" className="uppercase">
                By Menu Type
              </Text>
              <div className="flex flex-wrap gap-1.5">
                {(kitchenSummary.by_menu || []).length === 0 ? (
                  <span className="text-[12px] text-ink-muted">No orders for this date</span>
                ) : (
                  kitchenSummary.by_menu.map((m) => (
                    <Badge key={m.menu_type} variant="muted">
                      {MENU_TYPE_LABELS[m.menu_type] || m.menu_type}: {m.boxes}
                    </Badge>
                  ))
                )}
              </div>
            </div>

            <div className="bg-canvas p-3 flex flex-col gap-1.5">
              <Text as="div" size="sm" weight="bold" tone="muted" className="uppercase">
                By Drop Point
              </Text>
              <div className="flex flex-wrap gap-1.5">
                {(kitchenSummary.by_location || []).length === 0 ? (
                  <span className="text-[12px] text-ink-muted">No deliveries scheduled</span>
                ) : (
                  kitchenSummary.by_location.map((l) => (
                    <Badge key={l.location} variant="sky">
                      {l.location}: {l.boxes}
                    </Badge>
                  ))
                )}
              </div>
            </div>
          </div>
        </Surface>
      )}

      {/* Filter & Book Toolbar */}
      <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3 relative z-20">
        <div className="flex flex-wrap items-center gap-3 flex-1 min-w-0">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search MEAL #, name, drop point..."
            className="w-full sm:w-[210px]"
          />
          <div className="w-full sm:w-[155px]">
            <DateInput value={filterDate} onChange={(e) => setFilterDate(e.target.value)} />
          </div>
          <div className="w-full sm:w-[155px]">
            <SearchableSelect
              options={SHIFT_OPTIONS}
              value={filterShift}
              onChange={setFilterShift}
              placeholder="All Shifts"
            />
          </div>
          <div className="w-full sm:w-[165px]">
            <SearchableSelect
              options={MEAL_SLOT_OPTIONS}
              value={filterSlot}
              onChange={setFilterSlot}
              placeholder="All Slots"
            />
          </div>
          <div className="w-full sm:w-[145px]">
            <SearchableSelect
              options={[
                { value: 'BOOKED', label: 'BOOKED' },
                { value: 'CONFIRMED', label: 'CONFIRMED' },
                { value: 'DELIVERED', label: 'DELIVERED' },
                { value: 'CANCELLED', label: 'CANCELLED' },
              ]}
              value={filterStatus}
              onChange={setFilterStatus}
              placeholder="All Statuses"
            />
          </div>
        </div>

        {canBook && (
          <Button
            variant={showForm ? 'white' : 'primary'}
            onClick={() => setShowForm((v) => !v)}
            leftIcon={<Icon as={showForm ? X : Plus} size="sm" />}
          >
            {showForm ? 'Close Form' : 'Book Shift Meal Box'}
          </Button>
        )}
      </Surface>

      {/* Book Meal Box Form */}
      {showForm && canBook && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-5 relative z-10">
          <div className="flex items-center gap-2">
            <Icon as={Utensils} size="md" className="text-sky" />
            <div>
              <Heading as="h2" size="lg">
                Book Shift Meal Box
              </Heading>
              <Text size="sm" tone="muted">
                Reserve your individual meal box or a group crew order for Shift 1 (Day) or Shift 2 (Night).
              </Text>
            </div>
          </div>

          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {canManage && (
              <div className="md:col-span-2">
                <FormField label="Employee / Crew Lead (Optional)">
                  <SearchableSelect
                    options={userOpts}
                    value={form.employee_id}
                    onChange={(v) => setForm((p) => ({ ...p, employee_id: v }))}
                    placeholder="Defaults to your account"
                  />
                </FormField>
              </div>
            )}

            <FormField label="Meal Date" required>
              <DateInput
                value={form.meal_date}
                onChange={(e) => setForm((p) => ({ ...p, meal_date: e.target.value }))}
                required
              />
            </FormField>

            <FormField label="Booking Time" required>
              <TimeInput
                value={form.booking_time}
                onChange={(e) => setForm((p) => ({ ...p, booking_time: e.target.value }))}
                required
              />
            </FormField>

            <FormField label="Work Shift" required>
              <SearchableSelect
                options={SHIFT_OPTIONS}
                value={form.shift}
                onChange={(v) => setForm((p) => ({ ...p, shift: v || 'SHIFT_1' }))}
              />
            </FormField>

            <FormField label="Meal Slot" required>
              <SearchableSelect
                options={MEAL_SLOT_OPTIONS}
                value={form.meal_slot}
                onChange={(v) => setForm((p) => ({ ...p, meal_slot: v || 'LUNCH' }))}
              />
            </FormField>

            <FormField label="Menu / Dietary Type" required>
              <SearchableSelect
                options={MENU_TYPE_OPTIONS}
                value={form.menu_type}
                onChange={(v) => setForm((p) => ({ ...p, menu_type: v || 'REGULAR' }))}
              />
            </FormField>

            <FormField label="Quantity (Boxes)" helper="Use 1 for personal, or >1 for crew batch order" required>
              <NumberInput
                value={form.quantity}
                onChange={(s) => setForm((p) => ({ ...p, quantity: s }))}
                min={1}
                suffix="Box"
              />
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Catering Drop Point" required>
                <SearchableSelect
                  options={cpOpts}
                  value={form.catering_point_id}
                  onChange={handlePointChange}
                  placeholder="Select Drop Point..."
                />
              </FormField>
            </div>

            <div className="md:col-span-2">
              <FormField label="Specific Delivery Location / Notes">
                <TextInput
                  value={form.notes}
                  onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
                  placeholder="Example: Workshop Bay 2 foreman desk, no spicy chili..."
                />
              </FormField>
            </div>

            <div className="md:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={() => setShowForm(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={submitting}>
                {submitting ? 'Booking...' : `Book ${form.quantity || 1} Meal Box(es)`}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      <DataTable
        title={`Shift Meal Box Orders (${total})`}
        columns={columns}
        data={items}
        loading={loading}
        emptyText="No shift meal box orders found for this filter."
        footer={
          <Pagination
            page={page}
            totalPages={totalPages}
            total={total}
            pageSize={pageSize}
            onPageChange={setPage}
          />
        }
      />
    </div>
  );
}
