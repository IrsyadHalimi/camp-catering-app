import { useCallback, useEffect, useMemo, useState } from 'react';
import { BedDouble, CheckCircle2, KeyRound, LogIn, LogOut, Plus, X, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import {
  Badge,
  Button,
  DateInput,
  Heading,
  Icon,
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
  MESS_PURPOSE_LABELS,
  MESS_PURPOSE_OPTIONS,
  ROOM_TYPE_LABELS,
  ROOM_TYPE_OPTIONS,
  addDaysISO,
  formatTime,
  getStatusBadgeVariant,
  nowTimeISO,
  todayISO,
} from '../utils/format';

export function MessPage({ initialSearch = '', searchNonce = 0 }) {
  const { user, hasPermission } = useAuth();
  const confirm = useConfirm();
  const toast = useToast();

  const canViewAll = hasPermission('mess:view_all') || hasPermission('mess:manage');
  const canManage = hasPermission('mess:manage');
  const canBook = hasPermission('mess:book') || canManage;

  const [scope, setScope] = useState(canViewAll ? 'all' : 'mine');
  const [search, setSearch] = useState(initialSearch);
  const [filterStatus, setFilterStatus] = useState('');
  const [showForm, setShowForm] = useState(!canViewAll && canBook);
  const debouncedSearch = useDebounce(search, 300);

  useEffect(() => {
    if (searchNonce > 0 && initialSearch) setSearch(initialSearch);
  }, [initialSearch, searchNonce]);

  const [rooms, setRooms] = useState([]);
  const [users, setUsers] = useState([]);

  const loadRefs = useCallback(() => {
    apiRequest('/masters/rooms', { params: { page_size: 100 } })
      .then((res) => setRooms(res.items || []))
      .catch((err) => toast.error(err.message || 'Failed to load mess rooms.'));
    if (canManage) {
      apiRequest('/users', { params: { page_size: 100 } })
        .then((res) => setUsers(res.items || []))
        .catch((err) => toast.error(err.message || 'Failed to load employees list.'));
    }
  }, [canManage, toast]);

  useEffect(() => {
    loadRefs();
  }, [loadRefs]);

  const queryParams = useMemo(
    () => ({
      scope,
      search: debouncedSearch || undefined,
      status: filterStatus || undefined,
    }),
    [scope, debouncedSearch, filterStatus]
  );

  const { items, total, page, pageSize, totalPages, setPage, loading, refetch } = usePaginatedQuery('/mess', {
    params: queryParams,
    pageSize: 10,
  });

  // Create Form State
  const [form, setForm] = useState({
    employee_id: '',
    preferred_room_type: 'SHARED_2',
    purpose: 'ROSTER_ON',
    arrival_date: todayISO(),
    arrival_time: nowTimeISO(),
    checkout_date: addDaysISO(todayISO(), 14),
    checkout_time: '12:00',
    notes: '',
  });
  const [submitting, setSubmitting] = useState(false);

  // Approve & Room Allocation Panel
  const [assignTarget, setAssignTarget] = useState(null);
  const [assignRoomId, setAssignRoomId] = useState('');
  const [assignNotes, setAssignNotes] = useState('');
  const [busyAction, setBusyAction] = useState(false);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (form.checkout_date < form.arrival_date) {
      toast.warning('Check-out date cannot be earlier than arrival date.');
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiRequest('/mess', {
        method: 'POST',
        body: {
          employee_id: canManage && form.employee_id ? form.employee_id : null,
          preferred_room_type: form.preferred_room_type,
          purpose: form.purpose,
          arrival_date: form.arrival_date,
          arrival_time: form.arrival_time || '08:00',
          checkout_date: form.checkout_date,
          checkout_time: form.checkout_time || '12:00',
          notes: form.notes || null,
        },
      });
      toast.success(`Mess booking ${created.booking_number} submitted successfully.`);
      setShowForm(false);
      setForm((p) => ({ ...p, notes: '' }));
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to submit mess booking.');
    } finally {
      setSubmitting(false);
    }
  };

  const openAssignPanel = (row) => {
    setShowForm(false);
    setAssignTarget(row);
    setAssignRoomId(row.room_id || '');
    setAssignNotes(row.admin_notes || '');
  };

  const handleApproveRoom = async (e) => {
    e.preventDefault();
    if (!assignTarget || !assignRoomId) {
      toast.warning('Please select an available mess room first.');
      return;
    }
    setBusyAction(true);
    try {
      const updated = await apiRequest(`/mess/${assignTarget.id}/approve`, {
        method: 'POST',
        body: { room_id: assignRoomId, admin_notes: assignNotes || null },
      });
      toast.success(
        `Booking ${updated.booking_number} approved and assigned to Room ${updated.room_number}.`
      );
      setAssignTarget(null);
      loadRefs();
      refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to approve mess booking.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleLifecycleAction = async (row, action, label, variant = 'primary') => {
    const ok = await confirm({
      title: `${label} — ${row.booking_number}?`,
      message: `Confirm "${label}" for ${row.employee_name}${row.room_number ? ` (Room ${row.room_number})` : ''}?`,
      confirmLabel: label,
      variant,
    });
    if (!ok) return;
    try {
      await apiRequest(`/mess/${row.id}/${action}`, {
        method: 'POST',
        body: action === 'cancel' ? undefined : { admin_notes: `${label} processed via CampFlow` },
      });
      toast.success(`Booking ${row.booking_number} updated (${label}).`);
      loadRefs();
      refetch();
    } catch (err) {
      toast.error(err.message || `Failed to process ${label.toLowerCase()}.`);
    }
  };

  const roomOpts = rooms
    .filter((r) => r.status === 'AVAILABLE' && r.is_active)
    .map((r) => ({
      value: r.id,
      label: `${r.block_code} / Room ${r.room_number} (${ROOM_TYPE_LABELS[r.room_type] || r.room_type})`,
      description: `${r.available_beds} of ${r.bed_capacity} bed(s) free • ${r.facilities || '-'}`,
    }));

  const userOpts = users.map((u) => ({
    value: u.id,
    label: `${u.full_name} (${u.employee_code})`,
    description: u.department_name || u.email,
  }));

  const columns = [
    {
      key: 'booking_number',
      label: 'Booking # / Guest',
      render: (_, r) => (
        <div>
          <div className="font-bold text-brand">{r.booking_number}</div>
          <div className="font-bold text-ink">{r.employee_name}</div>
          <div className="text-[12px] text-ink-muted">
            {r.employee_code} {r.department_name ? `• ${r.department_name}` : ''}
          </div>
        </div>
      ),
    },
    {
      key: 'stay',
      label: 'Arrival & Check-Out',
      render: (_, r) => (
        <div>
          <div className="font-bold text-ink">
            In: {r.arrival_date} {formatTime(r.arrival_time)}
          </div>
          <div className="text-[12px] text-ink-muted">
            Out: {r.checkout_date} {formatTime(r.checkout_time)} ({r.nights} night{r.nights > 1 ? 's' : ''})
          </div>
        </div>
      ),
    },
    {
      key: 'room',
      label: 'Room Allocation',
      render: (_, r) =>
        r.room_number ? (
          <div>
            <div className="font-bold text-brand">
              {r.block_code} — Room {r.room_number}
            </div>
            <div className="text-[12px] text-ink-muted">{r.block_name}</div>
          </div>
        ) : (
          <div>
            <Badge variant="muted">Unassigned</Badge>
            <div className="text-[12px] text-ink-muted mt-0.5">
              Pref: {ROOM_TYPE_LABELS[r.preferred_room_type] || r.preferred_room_type}
            </div>
          </div>
        ),
    },
    {
      key: 'purpose',
      label: 'Purpose / Notes',
      render: (_, r) => (
        <div className="max-w-[200px]">
          <div className="font-bold text-ink">{MESS_PURPOSE_LABELS[r.purpose] || r.purpose}</div>
          <div className="text-[12px] text-ink-muted truncate" title={r.notes || ''}>
            {r.notes || '-'}
          </div>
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
          {canManage && r.status === 'PENDING' && (
            <>
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Icon as={KeyRound} size={13} />}
                onClick={() => openAssignPanel(r)}
              >
                Assign Room
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-danger"
                onClick={() => handleLifecycleAction(r, 'reject', 'Reject Booking', 'danger')}
              >
                Reject
              </Button>
            </>
          )}
          {canManage && r.status === 'APPROVED' && (
            <>
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Icon as={LogIn} size={13} />}
                onClick={() => handleLifecycleAction(r, 'check-in', 'Check In Guest', 'primary')}
              >
                Check In
              </Button>
              <Button variant="white" size="sm" onClick={() => openAssignPanel(r)}>
                Change Room
              </Button>
            </>
          )}
          {canManage && r.status === 'CHECKED_IN' && (
            <Button
              variant="sky"
              size="sm"
              leftIcon={<Icon as={LogOut} size={13} />}
              onClick={() => handleLifecycleAction(r, 'check-out', 'Check Out Guest', 'primary')}
            >
              Check Out
            </Button>
          )}
          {!canManage && ['PENDING', 'APPROVED'].includes(r.status) && r.employee_id === user?.id && (
            <Button
              variant="ghost"
              size="sm"
              className="text-danger"
              leftIcon={<Icon as={XCircle} size={13} />}
              onClick={() => handleLifecycleAction(r, 'cancel', 'Cancel Booking', 'danger')}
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
      {/* Scope Tabs */}
      {canViewAll && (
        <div className="flex flex-wrap gap-2">
          <Button variant={scope === 'all' ? 'primary' : 'white'} size="sm" onClick={() => setScope('all')}>
            All Site Mess Bookings
          </Button>
          <Button variant={scope === 'mine' ? 'primary' : 'white'} size="sm" onClick={() => setScope('mine')}>
            My Mess Bookings
          </Button>
        </div>
      )}

      {/* Live Room Availability Strip */}
      {rooms.length > 0 && (
        <Surface elevation="sm" className="p-4 flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <Text as="div" size="sm" weight="bold" tone="secondary" className="uppercase">
              Live Mess Room Availability ({rooms.filter((r) => r.available_beds > 0).length} rooms with free beds)
            </Text>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
            {rooms.map((r) => {
              const isMaint = r.status === 'MAINTENANCE';
              const isFull = !isMaint && r.available_beds === 0;
              return (
                <div
                  key={r.id}
                  className={`p-2.5 flex flex-col gap-0.5 ${
                    isMaint ? 'bg-danger-soft' : isFull ? 'bg-canvas' : 'bg-sky-tint'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-[12px] font-bold text-ink">{r.room_number}</span>
                    <span className="text-[11px] font-bold text-ink-muted">{r.block_code}</span>
                  </div>
                  <div
                    className={`text-[12px] font-bold ${
                      isMaint ? 'text-danger' : isFull ? 'text-ink-muted' : 'text-brand'
                    }`}
                  >
                    {isMaint ? 'Maint.' : `${r.occupied_beds}/${r.bed_capacity} beds`}
                  </div>
                </div>
              );
            })}
          </div>
        </Surface>
      )}

      {/* Filter & Create Toolbar */}
      <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3 relative z-20">
        <div className="flex flex-wrap items-center gap-3 flex-1 min-w-0">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search MESS #, employee name or ID..."
            className="w-full sm:w-[260px]"
          />
          <div className="w-full sm:w-[180px]">
            <SearchableSelect
              options={[
                { value: 'PENDING', label: 'PENDING' },
                { value: 'APPROVED', label: 'APPROVED' },
                { value: 'CHECKED_IN', label: 'CHECKED IN' },
                { value: 'CHECKED_OUT', label: 'CHECKED OUT' },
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
              setAssignTarget(null);
              setShowForm((v) => !v);
            }}
            leftIcon={<Icon as={showForm ? X : Plus} size="sm" />}
          >
            {showForm ? 'Close Form' : 'Book Mess Room'}
          </Button>
        )}
      </Surface>

      {/* New Mess Room Booking Form */}
      {showForm && canBook && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-5 relative z-10">
          <div className="flex items-center gap-2">
            <Icon as={BedDouble} size="md" className="text-brand" />
            <div>
              <Heading as="h2" size="lg">
                Request Mess Room for Site Arrival
              </Heading>
              <Text size="sm" tone="muted">
                Submit your arrival and check-out schedule so Camp Admin can assign an available mess room.
              </Text>
            </div>
          </div>

          <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {canManage && (
              <div className="md:col-span-2">
                <FormField label="Employee / Incoming Guest (Leave blank for yourself)">
                  <SearchableSelect
                    options={userOpts}
                    value={form.employee_id}
                    onChange={(v) => setForm((p) => ({ ...p, employee_id: v }))}
                    placeholder="Select Employee (Optional)"
                  />
                </FormField>
              </div>
            )}

            <FormField label="Preferred Room Type" required>
              <SearchableSelect
                options={ROOM_TYPE_OPTIONS}
                value={form.preferred_room_type}
                onChange={(v) => setForm((p) => ({ ...p, preferred_room_type: v || 'SHARED_2' }))}
              />
            </FormField>

            <FormField label="Purpose of Stay" required>
              <SearchableSelect
                options={MESS_PURPOSE_OPTIONS}
                value={form.purpose}
                onChange={(v) => setForm((p) => ({ ...p, purpose: v || 'ROSTER_ON' }))}
              />
            </FormField>

            <FormField label="Arrival Date" required>
              <DateInput
                value={form.arrival_date}
                onChange={(e) => setForm((p) => ({ ...p, arrival_date: e.target.value }))}
                required
              />
            </FormField>

            <FormField label="Arrival Time" required>
              <TimeInput
                value={form.arrival_time}
                onChange={(e) => setForm((p) => ({ ...p, arrival_time: e.target.value }))}
                required
              />
            </FormField>

            <FormField label="Check-Out Date" required>
              <DateInput
                value={form.checkout_date}
                onChange={(e) => setForm((p) => ({ ...p, checkout_date: e.target.value }))}
                required
              />
            </FormField>

            <FormField label="Check-Out Time" required>
              <TimeInput
                value={form.checkout_time}
                onChange={(e) => setForm((p) => ({ ...p, checkout_time: e.target.value }))}
                required
              />
            </FormField>

            <div className="md:col-span-2 lg:col-span-4">
              <FormField label="Arrival Notes / Flight / Bus Info">
                <Textarea
                  rows={2}
                  value={form.notes}
                  onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
                  placeholder="Example: Arriving on morning site bus, returning for 14-day roster rotation..."
                />
              </FormField>
            </div>

            <div className="md:col-span-2 lg:col-span-4 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={() => setShowForm(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={submitting}>
                {submitting ? 'Submitting...' : 'Submit Mess Booking'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Camp Admin Room Assignment Panel */}
      {assignTarget && canManage && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4 relative z-10">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Icon as={CheckCircle2} size="md" className="text-brand" />
              <div>
                <Heading as="h2" size="lg">
                  Approve &amp; Assign Mess Room — {assignTarget.booking_number}
                </Heading>
                <Text size="sm" tone="muted">
                  Guest: <strong>{assignTarget.employee_name}</strong> &bull; Stay: {assignTarget.arrival_date} to{' '}
                  {assignTarget.checkout_date} &bull; Requested:{' '}
                  {ROOM_TYPE_LABELS[assignTarget.preferred_room_type]}
                </Text>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setAssignTarget(null)}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleApproveRoom} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
            <div className="md:col-span-2">
              <FormField label="Select Available Mess Room" required>
                <SearchableSelect
                  options={roomOpts}
                  value={assignRoomId}
                  onChange={setAssignRoomId}
                  placeholder="Choose room with free beds..."
                />
              </FormField>
            </div>
            <FormField label="Camp Reception Notes">
              <TextInput
                value={assignNotes}
                onChange={(e) => setAssignNotes(e.target.value)}
                placeholder="Key pickup instructions, bed number..."
              />
            </FormField>
            <div className="md:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="white" onClick={() => setAssignTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={busyAction}>
                {busyAction ? 'Saving...' : 'Confirm Room Assignment'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Bookings Table */}
      <DataTable
        title={`Mess Room Bookings (${total})`}
        columns={columns}
        data={items}
        loading={loading}
        emptyText="No mess room bookings found."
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
