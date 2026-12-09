import { useCallback, useEffect, useMemo, useState } from 'react';
import { Car, CheckCircle2, Fuel, KeyRound, Play, Plus, RotateCcw, X, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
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
  Textarea,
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
  RETURN_CONDITION_OPTIONS,
  VEHICLE_TYPE_LABELS,
  formatKm,
  formatTime,
  getStatusBadgeVariant,
  nowTimeISO,
  todayISO,
} from '../utils/format';

export function VehiclesPage({ initialSearch = '', searchNonce = 0 }) {
  const { user, hasPermission } = useAuth();
  const confirm = useConfirm();
  const toast = useToast();

  const canViewAll = hasPermission('vehicle:view_all') || hasPermission('vehicle:manage');
  const canManage = hasPermission('vehicle:manage');
  const canBook = hasPermission('vehicle:book') || canManage;

  const [scope, setScope] = useState(canViewAll ? 'all' : 'mine');
  const [search, setSearch] = useState(initialSearch);
  const [filterStatus, setFilterStatus] = useState('');
  const [showForm, setShowForm] = useState(!canViewAll && canBook);
  const debouncedSearch = useDebounce(search, 300);

  useEffect(() => {
    if (searchNonce > 0 && initialSearch) setSearch(initialSearch);
  }, [initialSearch, searchNonce]);

  const [vehicles, setVehicles] = useState([]);

  const loadVehicles = useCallback(() => {
    apiRequest('/masters/vehicles', { params: { page_size: 100 } })
      .then((res) => setVehicles(res.items || []))
      .catch((err) => toast.error(err.message || 'Failed to load Light Vehicle fleet.'));
  }, [toast]);

  useEffect(() => {
    loadVehicles();
  }, [loadVehicles]);

  const queryParams = useMemo(
    () => ({
      scope,
      search: debouncedSearch || undefined,
      status: filterStatus || undefined,
    }),
    [scope, debouncedSearch, filterStatus]
  );

  const { items, total, page, pageSize, totalPages, setPage, loading, refetch } = usePaginatedQuery(
    '/vehicles',
    { params: queryParams, pageSize: 10 }
  );

  // Request LV Form
  const [form, setForm] = useState({
    vehicle_id: '',
    usage_date: todayISO(),
    start_time: nowTimeISO(),
    expected_return_date: todayISO(),
    expected_return_time: '17:00',
    destination: '',
    purpose: '',
    passenger_count: '2',
    driver_name: user?.full_name || '',
    notes: '',
  });
  const [submitting, setSubmitting] = useState(false);

  // Dispatcher Panels: approve | dispatch | return
  const [panelMode, setPanelMode] = useState('');
  const [activeBooking, setActiveBooking] = useState(null);
  const [approveForm, setApproveForm] = useState({ vehicle_id: '', dispatcher_notes: '' });
  const [dispatchForm, setDispatchForm] = useState({
    odometer_start: '0',
    fuel_out_pct: '80',
    driver_name: '',
    dispatcher_notes: '',
  });
  const [returnForm, setReturnForm] = useState({
    odometer_end: '0',
    fuel_in_pct: '60',
    return_condition: 'GOOD',
    dispatcher_notes: '',
  });
  const [busyAction, setBusyAction] = useState(false);

  const closePanels = () => {
    setPanelMode('');
    setActiveBooking(null);
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (form.expected_return_date < form.usage_date) {
      toast.warning('Expected return date cannot be earlier than usage date.');
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest('/vehicles', {
        method: 'POST',
        body: {
          vehicle_id: form.vehicle_id || null,
          usage_date: form.usage_date,
          start_time: form.start_time || '07:00',
          expected_return_date: form.expected_return_date,
          expected_return_time: form.expected_return_time || '17:00',
          destination: form.destination.trim(),
          purpose: form.purpose.trim(),
          passenger_count: Math.max(1, Number(form.passenger_count || 1)),
          driver_name: form.driver_name.trim(),
          notes: form.notes || null,
        },
      });
      toast.success(`Light Vehicle request ${created.booking_number} submitted.`);
      setShowForm(false);
      setForm((p) => ({ ...p, destination: '', purpose: '', notes: '' }));
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to submit Light Vehicle request.');
    } finally {
      setSubmitting(false);
    }
  };

  const openApprove = (row) => {
    setShowForm(false);
    setActiveBooking(row);
    setApproveForm({ vehicle_id: row.vehicle_id || '', dispatcher_notes: row.dispatcher_notes || '' });
    setPanelMode('approve');
  };

  const openDispatch = (row) => {
    setShowForm(false);
    const veh = vehicles.find((v) => v.id === row.vehicle_id);
    setActiveBooking(row);
    setDispatchForm({
      odometer_start: veh ? String(veh.current_odometer) : '0',
      fuel_out_pct: veh ? String(veh.fuel_level_pct) : '80',
      driver_name: row.driver_name || '',
      dispatcher_notes: '',
    });
    setPanelMode('dispatch');
  };

  const openReturn = (row) => {
    setShowForm(false);
    setActiveBooking(row);
    setReturnForm({
      odometer_end: String(row.odometer_start || 0),
      fuel_in_pct: String(Math.max(10, (row.fuel_out_pct || 80) - 20)),
      return_condition: 'GOOD',
      dispatcher_notes: '',
    });
    setPanelMode('return');
  };

  const handleApproveSubmit = async (e) => {
    e.preventDefault();
    if (!activeBooking || !approveForm.vehicle_id) {
      toast.warning('Please select a Light Vehicle unit to assign.');
      return;
    }
    setBusyAction(true);
    try {
      const updated = await apiRequest(`/vehicles/${activeBooking.id}/approve`, {
        method: 'POST',
        body: approveForm,
      });
      toast.success(`Booking ${updated.booking_number} approved with ${updated.vehicle_code}.`);
      closePanels();
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to approve vehicle booking.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleDispatchSubmit = async (e) => {
    e.preventDefault();
    if (!activeBooking) return;
    setBusyAction(true);
    try {
      const updated = await apiRequest(`/vehicles/${activeBooking.id}/dispatch`, {
        method: 'POST',
        body: {
          odometer_start: Number(dispatchForm.odometer_start || 0),
          fuel_out_pct: Number(dispatchForm.fuel_out_pct || 0),
          driver_name: dispatchForm.driver_name.trim() || null,
          dispatcher_notes: dispatchForm.dispatcher_notes || null,
        },
      });
      toast.success(`Vehicle ${updated.vehicle_code} dispatched for ${updated.booking_number}.`);
      closePanels();
      loadVehicles();
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to dispatch vehicle.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleReturnSubmit = async (e) => {
    e.preventDefault();
    if (!activeBooking) return;
    setBusyAction(true);
    try {
      const updated = await apiRequest(`/vehicles/${activeBooking.id}/return`, {
        method: 'POST',
        body: {
          odometer_end: Number(returnForm.odometer_end || 0),
          fuel_in_pct: Number(returnForm.fuel_in_pct || 0),
          return_condition: returnForm.return_condition,
          dispatcher_notes: returnForm.dispatcher_notes || null,
        },
      });
      toast.success(
        `Vehicle ${updated.vehicle_code} returned (${formatKm(updated.distance_km)} driven).`
      );
      closePanels();
      loadVehicles();
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to record vehicle return.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleRejectOrCancel = async (row, action, label) => {
    const ok = await confirm({
      title: `${label} — ${row.booking_number}?`,
      message: `Confirm "${label}" for Light Vehicle request to ${row.destination}?`,
      confirmLabel: label,
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await apiRequest(`/vehicles/${row.id}/${action}`, {
        method: 'POST',
        body: action === 'cancel' ? undefined : { dispatcher_notes: `${label} via CampFlow` },
      });
      toast.success(`Booking ${row.booking_number} updated (${label}).`);
      refetch();
    } catch (err) {
      toast.error(err.message || `Failed to ${label.toLowerCase()}.`);
    }
  };

  const vehicleOpts = vehicles
    .filter((v) => v.is_active && v.status !== 'MAINTENANCE')
    .map((v) => ({
      value: v.id,
      label: `${v.unit_code} — ${v.brand_model} (${v.plate_number})`,
      description: `${v.seat_capacity} seats • ${formatKm(v.current_odometer)} • Fuel ${v.fuel_level_pct}% • ${v.status}`,
    }));

  const estDistance =
    activeBooking && panelMode === 'return'
      ? Math.max(0, Number(returnForm.odometer_end || 0) - Number(activeBooking.odometer_start || 0))
      : 0;

  const columns = [
    {
      key: 'booking_number',
      label: 'Booking # / Schedule',
      render: (_, r) => (
        <div>
          <div className="font-bold text-brand">{r.booking_number}</div>
          <div className="text-[12px] text-ink-muted">
            {r.usage_date} {formatTime(r.start_time)} -&gt; {r.expected_return_date}{' '}
            {formatTime(r.expected_return_time)}
          </div>
        </div>
      ),
    },
    {
      key: 'vehicle_code',
      label: 'Light Vehicle (LV)',
      render: (_, r) =>
        r.vehicle_code ? (
          <div>
            <div className="font-bold text-ink">
              {r.vehicle_code} ({r.vehicle_plate})
            </div>
            <div className="text-[12px] text-ink-muted">{r.vehicle_model}</div>
          </div>
        ) : (
          <Badge variant="muted">Pending Assignment</Badge>
        ),
    },
    {
      key: 'destination',
      label: 'Destination & Purpose',
      render: (_, r) => (
        <div className="max-w-[220px]">
          <div className="font-bold text-ink truncate">{r.destination}</div>
          <div className="text-[12px] text-ink-muted truncate" title={r.purpose}>
            {r.purpose}
          </div>
        </div>
      ),
    },
    {
      key: 'driver_name',
      label: 'Requester / Driver',
      render: (_, r) => (
        <div>
          <div className="font-bold text-ink">{r.driver_name}</div>
          <div className="text-[12px] text-ink-muted">
            Req: {r.requester_name} &bull; {r.passenger_count} pax
          </div>
        </div>
      ),
    },
    {
      key: 'odometer',
      label: 'Odometer / Trip KM',
      render: (_, r) =>
        r.odometer_start !== null ? (
          <div>
            <div className="font-bold text-ink">
              {formatKm(r.odometer_start)}
              {r.odometer_end !== null ? ` -> ${formatKm(r.odometer_end)}` : ''}
            </div>
            {r.distance_km !== null && (
              <div className="text-[12px] text-brand font-bold">Trip: {formatKm(r.distance_km)}</div>
            )}
          </div>
        ) : (
          <span className="text-[12px] text-ink-muted">-</span>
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
          {canManage && r.status === 'PENDING' && (
            <>
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Icon as={KeyRound} size={13} />}
                onClick={() => openApprove(r)}
              >
                Approve
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-danger"
                onClick={() => handleRejectOrCancel(r, 'reject', 'Reject Request')}
              >
                Reject
              </Button>
            </>
          )}
          {canManage && r.status === 'APPROVED' && (
            <Button
              variant="primary"
              size="sm"
              leftIcon={<Icon as={Play} size={13} />}
              onClick={() => openDispatch(r)}
            >
              Dispatch Out
            </Button>
          )}
          {canManage && r.status === 'DISPATCHED' && (
            <Button
              variant="sky"
              size="sm"
              leftIcon={<Icon as={RotateCcw} size={13} />}
              onClick={() => openReturn(r)}
            >
              Record Return
            </Button>
          )}
          {!canManage && ['PENDING', 'APPROVED'].includes(r.status) && r.requester_id === user?.id && (
            <Button
              variant="ghost"
              size="sm"
              className="text-danger"
              leftIcon={<Icon as={XCircle} size={13} />}
              onClick={() => handleRejectOrCancel(r, 'cancel', 'Cancel Request')}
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
            All LV Bookings
          </Button>
          <Button variant={scope === 'mine' ? 'primary' : 'white'} size="sm" onClick={() => setScope('mine')}>
            My LV Trips
          </Button>
        </div>
      )}

      {/* Live Fleet Status Strip */}
      {vehicles.length > 0 && (
        <Surface elevation="sm" className="p-4 flex flex-col gap-3">
          <Text as="div" size="sm" weight="bold" tone="secondary" className="uppercase">
            Live Light Vehicle Fleet ({vehicles.filter((v) => v.status === 'AVAILABLE').length} of{' '}
            {vehicles.length} Available)
          </Text>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
            {vehicles.map((v) => (
              <div
                key={v.id}
                className={`p-3 flex flex-col gap-1 ${
                  v.status === 'AVAILABLE'
                    ? 'bg-sky-tint'
                    : v.status === 'MAINTENANCE'
                      ? 'bg-danger-soft'
                      : 'bg-canvas'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-bold text-ink text-[14px]">{v.unit_code}</span>
                  <Badge variant={getStatusBadgeVariant(v.status)}>{v.status}</Badge>
                </div>
                <div className="text-[12px] text-ink-secondary truncate">{v.brand_model}</div>
                <div className="text-[12px] text-ink-muted flex items-center justify-between">
                  <span>{formatKm(v.current_odometer)}</span>
                  <span className="inline-flex items-center gap-1">
                    <Icon as={Fuel} size={12} /> {v.fuel_level_pct}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </Surface>
      )}

      {/* Filter & Request Toolbar */}
      <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3 relative z-20">
        <div className="flex flex-wrap items-center gap-3 flex-1 min-w-0">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search LV #, destination, driver..."
            className="w-full sm:w-[260px]"
          />
          <div className="w-full sm:w-[180px]">
            <SearchableSelect
              options={[
                { value: 'PENDING', label: 'PENDING' },
                { value: 'APPROVED', label: 'APPROVED' },
                { value: 'DISPATCHED', label: 'DISPATCHED (ON TRIP)' },
                { value: 'RETURNED', label: 'RETURNED' },
                { value: 'REJECTED', label: 'REJECTED' },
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
            onClick={() => {
              closePanels();
              setShowForm((v) => !v);
            }}
            leftIcon={<Icon as={showForm ? X : Plus} size="sm" />}
          >
            {showForm ? 'Close Form' : 'Borrow Light Vehicle (LV)'}
          </Button>
        )}
      </Surface>

      {/* Request Light Vehicle Form */}
      {showForm && canBook && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-5 relative z-10">
          <div className="flex items-center gap-2">
            <Icon as={Car} size="md" className="text-brand" />
            <div>
              <Heading as="h2" size="lg">
                Request Operational Light Vehicle (LV)
              </Heading>
              <Text size="sm" tone="muted">
                Specify your trip schedule, destination, and authorized driver for Fleet Dispatcher approval.
              </Text>
            </div>
          </div>

          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <FormField label="Usage Date" required>
              <DateInput
                value={form.usage_date}
                onChange={(e) => setForm((p) => ({ ...p, usage_date: e.target.value }))}
                required
              />
            </FormField>
            <FormField label="Departure Time" required>
              <TimeInput
                value={form.start_time}
                onChange={(e) => setForm((p) => ({ ...p, start_time: e.target.value }))}
                required
              />
            </FormField>
            <FormField label="Expected Return Date" required>
              <DateInput
                value={form.expected_return_date}
                onChange={(e) => setForm((p) => ({ ...p, expected_return_date: e.target.value }))}
                required
              />
            </FormField>
            <FormField label="Expected Return Time" required>
              <TimeInput
                value={form.expected_return_time}
                onChange={(e) => setForm((p) => ({ ...p, expected_return_time: e.target.value }))}
                required
              />
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Preferred LV Unit (Optional)">
                <SearchableSelect
                  options={vehicleOpts}
                  value={form.vehicle_id}
                  onChange={(v) => setForm((p) => ({ ...p, vehicle_id: v }))}
                  placeholder="Let Fleet Dispatcher assign..."
                />
              </FormField>
            </div>

            <FormField label="Authorized Driver Name" required>
              <TextInput
                value={form.driver_name}
                onChange={(e) => setForm((p) => ({ ...p, driver_name: e.target.value }))}
                placeholder="Driver with valid Mine Permit (KIMPER)"
                required
              />
            </FormField>

            <FormField label="Passengers" required>
              <NumberInput
                value={form.passenger_count}
                onChange={(s) => setForm((p) => ({ ...p, passenger_count: s }))}
                min={1}
                suffix="Pax"
              />
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Destination / Site Route" required>
                <TextInput
                  value={form.destination}
                  onChange={(e) => setForm((p) => ({ ...p, destination: e.target.value }))}
                  placeholder="Example: Pit North Dewatering -> Main Workshop"
                  required
                />
              </FormField>
            </div>

            <div className="md:col-span-2">
              <FormField label="Trip Purpose" required>
                <TextInput
                  value={form.purpose}
                  onChange={(e) => setForm((p) => ({ ...p, purpose: e.target.value }))}
                  placeholder="Example: Routine safety inspection, spare part pickup..."
                  required
                />
              </FormField>
            </div>

            <div className="md:col-span-2 lg:col-span-4">
              <FormField label="Additional Notes">
                <Textarea
                  rows={2}
                  value={form.notes}
                  onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
                  placeholder="Radio channel, equipment cargo, or special request..."
                />
              </FormField>
            </div>

            <div className="md:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={() => setShowForm(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={submitting}>
                {submitting ? 'Submitting...' : 'Submit LV Request'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Dispatcher Panel: APPROVE & ASSIGN LV */}
      {panelMode === 'approve' && activeBooking && canManage && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4 relative z-10">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Icon as={CheckCircle2} size="md" className="text-brand" />
              <div>
                <Heading as="h2" size="lg">
                  Approve &amp; Assign Light Vehicle — {activeBooking.booking_number}
                </Heading>
                <Text size="sm" tone="muted">
                  Requester: <strong>{activeBooking.requester_name}</strong> &bull; {activeBooking.passenger_count}{' '}
                  pax &bull; {activeBooking.destination}
                </Text>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={closePanels}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleApproveSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
            <div className="md:col-span-2">
              <FormField label="Assign Light Vehicle Unit" required>
                <SearchableSelect
                  options={vehicleOpts}
                  value={approveForm.vehicle_id}
                  onChange={(v) => setApproveForm((p) => ({ ...p, vehicle_id: v }))}
                  placeholder="Select available LV..."
                />
              </FormField>
            </div>
            <FormField label="Dispatcher Notes">
              <TextInput
                value={approveForm.dispatcher_notes}
                onChange={(e) => setApproveForm((p) => ({ ...p, dispatcher_notes: e.target.value }))}
                placeholder="Key handover, P2H reminder..."
              />
            </FormField>
            <div className="md:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={closePanels}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={busyAction}>
                {busyAction ? 'Saving...' : 'Confirm Assignment'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Dispatcher Panel: DISPATCH OUT */}
      {panelMode === 'dispatch' && activeBooking && canManage && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4 relative z-10">
          <div className="flex items-center justify-between gap-2">
            <div>
              <Heading as="h2" size="lg">
                Dispatch Vehicle Out — {activeBooking.vehicle_code} ({activeBooking.booking_number})
              </Heading>
              <Text size="sm" tone="muted">
                Record starting odometer and fuel gauge before releasing the key.
              </Text>
            </div>
            <Button variant="ghost" size="icon" onClick={closePanels}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleDispatchSubmit} className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
            <FormField label="Starting Odometer (KM)" required>
              <NumberInput
                value={dispatchForm.odometer_start}
                onChange={(s) => setDispatchForm((p) => ({ ...p, odometer_start: s }))}
                allowDecimal
                min={0}
                suffix="KM"
              />
            </FormField>
            <FormField label="Fuel Level Out (%)" required>
              <NumberInput
                value={dispatchForm.fuel_out_pct}
                onChange={(s) => setDispatchForm((p) => ({ ...p, fuel_out_pct: s }))}
                min={0}
                suffix="%"
              />
            </FormField>
            <FormField label="Driver Name" required>
              <TextInput
                value={dispatchForm.driver_name}
                onChange={(e) => setDispatchForm((p) => ({ ...p, driver_name: e.target.value }))}
                required
              />
            </FormField>
            <FormField label="Handover Notes">
              <TextInput
                value={dispatchForm.dispatcher_notes}
                onChange={(e) => setDispatchForm((p) => ({ ...p, dispatcher_notes: e.target.value }))}
                placeholder="P2H checked, buggy whip installed..."
              />
            </FormField>
            <div className="md:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={closePanels}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={busyAction}>
                {busyAction ? 'Dispatching...' : 'Confirm Vehicle Dispatch'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Dispatcher Panel: RECORD RETURN */}
      {panelMode === 'return' && activeBooking && canManage && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4 relative z-10">
          <div className="flex items-center justify-between gap-2">
            <div>
              <Heading as="h2" size="lg">
                Record Vehicle Return — {activeBooking.vehicle_code} ({activeBooking.booking_number})
              </Heading>
              <Text size="sm" tone="muted">
                Starting Odometer: <strong>{formatKm(activeBooking.odometer_start)}</strong> &bull; Calculated
                Trip Distance: <strong className="text-brand">{formatKm(estDistance)}</strong>
              </Text>
            </div>
            <Button variant="ghost" size="icon" onClick={closePanels}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleReturnSubmit} className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
            <FormField label="Ending Odometer (KM)" required>
              <NumberInput
                value={returnForm.odometer_end}
                onChange={(s) => setReturnForm((p) => ({ ...p, odometer_end: s }))}
                allowDecimal
                min={0}
                suffix="KM"
              />
            </FormField>
            <FormField label="Fuel Level In (%)" required>
              <NumberInput
                value={returnForm.fuel_in_pct}
                onChange={(s) => setReturnForm((p) => ({ ...p, fuel_in_pct: s }))}
                min={0}
                suffix="%"
              />
            </FormField>
            <FormField label="Vehicle Return Condition" required>
              <SearchableSelect
                options={RETURN_CONDITION_OPTIONS}
                value={returnForm.return_condition}
                onChange={(v) => setReturnForm((p) => ({ ...p, return_condition: v || 'GOOD' }))}
              />
            </FormField>
            <FormField label="Return Inspection Notes">
              <TextInput
                value={returnForm.dispatcher_notes}
                onChange={(e) => setReturnForm((p) => ({ ...p, dispatcher_notes: e.target.value }))}
                placeholder="Clean, no issues, or report defect..."
              />
            </FormField>
            <div className="md:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={closePanels}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={busyAction}>
                {busyAction ? 'Saving...' : 'Complete Return & Release LV'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Bookings Table */}
      <DataTable
        title={`Light Vehicle (LV) Borrowing History (${total})`}
        columns={columns}
        data={items}
        loading={loading}
        emptyText="No Light Vehicle bookings found."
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
