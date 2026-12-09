import { useCallback, useEffect, useState } from 'react';
import { BedDouble, Building2, Car, Layers, MapPin, Plus, Utensils, Wrench } from 'lucide-react';
import { apiRequest } from '../api/client';
import { Badge, Button, Heading, Icon, NumberInput, Surface, TextInput } from '../components/atoms';
import { FormField, Pagination, SearchableSelect } from '../components/molecules';
import { DataTable } from '../components/organisms';
import { useConfirm } from '../context/ConfirmContext';
import { useToast } from '../context/ToastContext';
import { usePaginatedQuery } from '../hooks/usePaginatedQuery';
import { usePersistedState } from '../hooks/usePersistedState';
import {
  ROOM_TYPE_LABELS,
  ROOM_TYPE_OPTIONS,
  VEHICLE_TYPE_LABELS,
  VEHICLE_TYPE_OPTIONS,
  formatKm,
  getStatusBadgeVariant,
} from '../utils/format';

export function MastersPage() {
  const toast = useToast();
  const confirm = useConfirm();
  const [tab, setTab] = usePersistedState('masters_subtab', 'rooms');
  const [sites, setSites] = useState([]);
  const [blocks, setBlocks] = useState([]);
  const [saving, setSaving] = useState(false);

  const loadRefs = useCallback(() => {
    Promise.all([
      apiRequest('/masters/sites', { params: { page_size: 100 } }),
      apiRequest('/masters/blocks', { params: { page_size: 100 } }),
    ])
      .then(([s, b]) => {
        setSites(s.items || []);
        setBlocks(b.items || []);
      })
      .catch((err) => toast.error(err.message || 'Failed to load master references.'));
  }, [toast]);

  useEffect(() => {
    loadRefs();
  }, [loadRefs]);

  const roomsQ = usePaginatedQuery('/masters/rooms', { pageSize: 10, enabled: tab === 'rooms' });
  const blocksQ = usePaginatedQuery('/masters/blocks', { pageSize: 10, enabled: tab === 'blocks' });
  const pointsQ = usePaginatedQuery('/masters/catering-points', { pageSize: 10, enabled: tab === 'catering' });
  const vehiclesQ = usePaginatedQuery('/masters/vehicles', { pageSize: 10, enabled: tab === 'vehicles' });
  const sitesQ = usePaginatedQuery('/masters/sites', { pageSize: 10, enabled: tab === 'sites' });
  const deptsQ = usePaginatedQuery('/masters/departments', { pageSize: 10, enabled: tab === 'departments' });

  // Forms
  const [roomForm, setRoomForm] = useState({
    room_number: '',
    block_id: '',
    room_type: 'SHARED_2',
    bed_capacity: '2',
    floor: 'Floor 1',
    facilities: 'AC, En-suite Bath, Wi-Fi',
  });
  const [blockForm, setBlockForm] = useState({
    code: '',
    name: '',
    site_id: '',
    occupancy_group: 'ALL',
    description: '',
  });
  const [cpForm, setCpForm] = useState({ code: '', name: '', site_id: '', description: '' });
  const [lvForm, setLvForm] = useState({
    unit_code: '',
    plate_number: '',
    brand_model: '',
    vehicle_type: 'DOUBLE_CABIN',
    seat_capacity: '5',
    site_id: '',
    current_odometer: '0',
    fuel_level_pct: '100',
  });
  const [siteForm, setSiteForm] = useState({ code: '', name: '', region: '' });
  const [deptForm, setDeptForm] = useState({ code: '', name: '' });

  const submitMaster = async (e, endpoint, body, onSuccess, label) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest(endpoint, { method: 'POST', body });
      onSuccess();
      loadRefs();
      toast.success(`${label} saved successfully.`);
    } catch (err) {
      toast.error(err.message || `Failed to save ${label.toLowerCase()}.`);
    } finally {
      setSaving(false);
    }
  };

  const toggleRoomMaint = async (row) => {
    const nextStatus = row.status === 'AVAILABLE' ? 'MAINTENANCE' : 'AVAILABLE';
    const ok = await confirm({
      title: `Set Room ${row.room_number} to ${nextStatus}?`,
      message:
        nextStatus === 'MAINTENANCE'
          ? 'Maintenance rooms cannot be assigned to new mess bookings.'
          : 'This room will become available for guest assignment again.',
      confirmLabel: nextStatus === 'MAINTENANCE' ? 'Set Maintenance' : 'Set Available',
      variant: nextStatus === 'MAINTENANCE' ? 'danger' : 'primary',
    });
    if (!ok) return;
    try {
      await apiRequest(`/masters/rooms/${row.id}`, {
        method: 'PATCH',
        body: { status: nextStatus },
      });
      toast.success(`Room ${row.room_number} is now ${nextStatus}.`);
      roomsQ.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to update room status.');
    }
  };

  const toggleVehicleMaint = async (row) => {
    const nextStatus = row.status === 'MAINTENANCE' ? 'AVAILABLE' : 'MAINTENANCE';
    const ok = await confirm({
      title: `Set ${row.unit_code} to ${nextStatus}?`,
      message:
        nextStatus === 'MAINTENANCE'
          ? 'Vehicle will be taken offline for workshop maintenance.'
          : 'Vehicle will be released back to the available LV pool.',
      confirmLabel: nextStatus === 'MAINTENANCE' ? 'Send to Maintenance' : 'Mark Available',
      variant: nextStatus === 'MAINTENANCE' ? 'danger' : 'primary',
    });
    if (!ok) return;
    try {
      await apiRequest(`/masters/vehicles/${row.id}`, {
        method: 'PATCH',
        body: { status: nextStatus },
      });
      toast.success(`Vehicle ${row.unit_code} is now ${nextStatus}.`);
      vehiclesQ.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to update vehicle status.');
    }
  };

  const siteOpts = sites.map((s) => ({ value: s.id, label: `${s.code} — ${s.name}` }));
  const blockOpts = blocks.map((b) => ({
    value: b.id,
    label: `${b.code} — ${b.name}`,
    description: b.site_name,
  }));

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2">
        {[
          { key: 'rooms', label: 'Mess Rooms', icon: BedDouble },
          { key: 'blocks', label: 'Camp Blocks', icon: MapPin },
          { key: 'catering', label: 'Catering Drop Points', icon: Utensils },
          { key: 'vehicles', label: 'Light Vehicles (LV)', icon: Car },
          { key: 'sites', label: 'Sites', icon: Building2 },
          { key: 'departments', label: 'Departments', icon: Layers },
        ].map((t) => (
          <Button
            key={t.key}
            variant={tab === t.key ? 'primary' : 'white'}
            onClick={() => setTab(t.key)}
            leftIcon={<Icon as={t.icon} size="sm" />}
          >
            {t.label}
          </Button>
        ))}
      </div>

      {/* 1. MESS ROOMS */}
      {tab === 'rooms' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4 relative z-20">
            <Heading as="h2" size="lg">Add Mess Room</Heading>
            <form
              onSubmit={(e) => {
                if (!roomForm.block_id) {
                  e.preventDefault();
                  toast.warning('Please select a Camp Block first.');
                  return;
                }
                submitMaster(
                  e,
                  '/masters/rooms',
                  { ...roomForm, bed_capacity: Math.max(1, Number(roomForm.bed_capacity || 1)) },
                  () => {
                    setRoomForm((p) => ({ ...p, room_number: '' }));
                    roomsQ.refetch();
                  },
                  'Mess Room'
                );
              }}
              className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-3 items-end"
            >
              <FormField label="Room Number" required>
                <TextInput
                  value={roomForm.room_number}
                  onChange={(e) => setRoomForm((p) => ({ ...p, room_number: e.target.value }))}
                  placeholder="B-204"
                  required
                />
              </FormField>
              <FormField label="Camp Block" required>
                <SearchableSelect
                  options={blockOpts}
                  value={roomForm.block_id}
                  onChange={(v) => setRoomForm((p) => ({ ...p, block_id: v }))}
                  placeholder="Select Block"
                />
              </FormField>
              <FormField label="Room Type" required>
                <SearchableSelect
                  options={ROOM_TYPE_OPTIONS}
                  value={roomForm.room_type}
                  onChange={(v) => setRoomForm((p) => ({ ...p, room_type: v || 'SHARED_2' }))}
                />
              </FormField>
              <FormField label="Bed Capacity" required>
                <NumberInput
                  value={roomForm.bed_capacity}
                  onChange={(s) => setRoomForm((p) => ({ ...p, bed_capacity: s }))}
                  min={1}
                  suffix="Beds"
                />
              </FormField>
              <FormField label="Facilities">
                <TextInput
                  value={roomForm.facilities}
                  onChange={(e) => setRoomForm((p) => ({ ...p, facilities: e.target.value }))}
                  placeholder="AC, Wi-Fi, Locker"
                />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Room
              </Button>
            </form>
          </Surface>

          <DataTable
            title={`Mess Rooms (${roomsQ.total})`}
            loading={roomsQ.loading}
            data={roomsQ.items}
            columns={[
              { key: 'room_number', label: 'Room', render: (v) => <span className="font-bold text-brand">{v}</span> },
              { key: 'block_name', label: 'Camp Block', render: (_, r) => `${r.block_code} — ${r.block_name}` },
              { key: 'room_type', label: 'Type', render: (v) => <Badge variant="sky">{ROOM_TYPE_LABELS[v] || v}</Badge> },
              {
                key: 'occupancy',
                label: 'Occupancy',
                render: (_, r) => (
                  <span className="font-bold">
                    {r.occupied_beds} / {r.bed_capacity} beds ({r.available_beds} free)
                  </span>
                ),
              },
              { key: 'status', label: 'Status', render: (v) => <Badge variant={getStatusBadgeVariant(v)}>{v}</Badge> },
              {
                key: 'actions',
                label: 'Action',
                render: (_, r) => (
                  <Button
                    variant="white"
                    size="sm"
                    leftIcon={<Icon as={Wrench} size={13} />}
                    onClick={() => toggleRoomMaint(r)}
                  >
                    {r.status === 'AVAILABLE' ? 'Set Maint.' : 'Set Ready'}
                  </Button>
                ),
              },
            ]}
            footer={
              <Pagination
                page={roomsQ.page}
                totalPages={roomsQ.totalPages}
                total={roomsQ.total}
                pageSize={roomsQ.pageSize}
                onPageChange={roomsQ.setPage}
              />
            }
          />
        </>
      )}

      {/* 2. CAMP BLOCKS */}
      {tab === 'blocks' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4 relative z-20">
            <Heading as="h2" size="lg">Add Camp Block</Heading>
            <form
              onSubmit={(e) => {
                if (!blockForm.site_id) {
                  e.preventDefault();
                  toast.warning('Please select a Site first.');
                  return;
                }
                submitMaster(
                  e,
                  '/masters/blocks',
                  blockForm,
                  () => {
                    setBlockForm({ code: '', name: '', site_id: blockForm.site_id, occupancy_group: 'ALL', description: '' });
                    blocksQ.refetch();
                  },
                  'Camp Block'
                );
              }}
              className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-3 items-end"
            >
              <FormField label="Block Code" required>
                <TextInput value={blockForm.code} onChange={(e) => setBlockForm((p) => ({ ...p, code: e.target.value }))} placeholder="BLK-D" required />
              </FormField>
              <FormField label="Block Name" required>
                <TextInput value={blockForm.name} onChange={(e) => setBlockForm((p) => ({ ...p, name: e.target.value }))} placeholder="Block D — Drilling Crew" required />
              </FormField>
              <FormField label="Site" required>
                <SearchableSelect options={siteOpts} value={blockForm.site_id} onChange={(v) => setBlockForm((p) => ({ ...p, site_id: v }))} placeholder="Select Site" />
              </FormField>
              <FormField label="Description">
                <TextInput value={blockForm.description} onChange={(e) => setBlockForm((p) => ({ ...p, description: e.target.value }))} placeholder="Notes..." />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Block
              </Button>
            </form>
          </Surface>
          <DataTable
            title={`Camp Blocks (${blocksQ.total})`}
            loading={blocksQ.loading}
            data={blocksQ.items}
            columns={[
              { key: 'code', label: 'Code', render: (v) => <span className="font-bold text-brand">{v}</span> },
              { key: 'name', label: 'Block Name' },
              { key: 'site_name', label: 'Site' },
              { key: 'room_count', label: 'Rooms' },
              { key: 'beds', label: 'Bed Occupancy', render: (_, r) => `${r.occupied_beds} / ${r.total_beds} beds` },
            ]}
            footer={<Pagination page={blocksQ.page} totalPages={blocksQ.totalPages} total={blocksQ.total} pageSize={blocksQ.pageSize} onPageChange={blocksQ.setPage} />}
          />
        </>
      )}

      {/* 3. CATERING DROP POINTS */}
      {tab === 'catering' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4 relative z-20">
            <Heading as="h2" size="lg">Add Catering Delivery Drop Point</Heading>
            <form
              onSubmit={(e) => {
                if (!cpForm.site_id) {
                  e.preventDefault();
                  toast.warning('Please select a Site first.');
                  return;
                }
                submitMaster(
                  e,
                  '/masters/catering-points',
                  cpForm,
                  () => {
                    setCpForm({ code: '', name: '', site_id: cpForm.site_id, description: '' });
                    pointsQ.refetch();
                  },
                  'Catering Drop Point'
                );
              }}
              className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3 items-end"
            >
              <FormField label="Code" required>
                <TextInput value={cpForm.code} onChange={(e) => setCpForm((p) => ({ ...p, code: e.target.value }))} placeholder="CP-PIT-S" required />
              </FormField>
              <FormField label="Drop Point Name" required>
                <TextInput value={cpForm.name} onChange={(e) => setCpForm((p) => ({ ...p, name: e.target.value }))} placeholder="Pit South Fuel Station" required />
              </FormField>
              <FormField label="Site" required>
                <SearchableSelect options={siteOpts} value={cpForm.site_id} onChange={(v) => setCpForm((p) => ({ ...p, site_id: v }))} placeholder="Select Site" />
              </FormField>
              <FormField label="Description">
                <TextInput value={cpForm.description} onChange={(e) => setCpForm((p) => ({ ...p, description: e.target.value }))} placeholder="Shift drop instructions..." />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Point
              </Button>
            </form>
          </Surface>
          <DataTable
            title={`Catering Drop Points (${pointsQ.total})`}
            loading={pointsQ.loading}
            data={pointsQ.items}
            columns={[
              { key: 'code', label: 'Code', render: (v) => <span className="font-bold text-brand">{v}</span> },
              { key: 'name', label: 'Drop Point Name' },
              { key: 'site_name', label: 'Site' },
              { key: 'description', label: 'Notes', render: (v) => v || '-' },
            ]}
            footer={<Pagination page={pointsQ.page} totalPages={pointsQ.totalPages} total={pointsQ.total} pageSize={pointsQ.pageSize} onPageChange={pointsQ.setPage} />}
          />
        </>
      )}

      {/* 4. LIGHT VEHICLES (LV) */}
      {tab === 'vehicles' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4 relative z-20">
            <Heading as="h2" size="lg">Register Light Vehicle (LV)</Heading>
            <form
              onSubmit={(e) => {
                if (!lvForm.site_id) {
                  e.preventDefault();
                  toast.warning('Please select a Site first.');
                  return;
                }
                submitMaster(
                  e,
                  '/masters/vehicles',
                  {
                    ...lvForm,
                    seat_capacity: Math.max(1, Number(lvForm.seat_capacity || 5)),
                    current_odometer: Number(lvForm.current_odometer || 0),
                    fuel_level_pct: Number(lvForm.fuel_level_pct || 100),
                  },
                  () => {
                    setLvForm({
                      unit_code: '',
                      plate_number: '',
                      brand_model: '',
                      vehicle_type: 'DOUBLE_CABIN',
                      seat_capacity: '5',
                      site_id: lvForm.site_id,
                      current_odometer: '0',
                      fuel_level_pct: '100',
                    });
                    vehiclesQ.refetch();
                  },
                  'Light Vehicle'
                );
              }}
              className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-3 items-end"
            >
              <FormField label="Unit Code" required>
                <TextInput value={lvForm.unit_code} onChange={(e) => setLvForm((p) => ({ ...p, unit_code: e.target.value }))} placeholder="LV-06" required />
              </FormField>
              <FormField label="Plate Number" required>
                <TextInput value={lvForm.plate_number} onChange={(e) => setLvForm((p) => ({ ...p, plate_number: e.target.value }))} placeholder="KT 8806 AB" required />
              </FormField>
              <FormField label="Brand & Model" required>
                <TextInput value={lvForm.brand_model} onChange={(e) => setLvForm((p) => ({ ...p, brand_model: e.target.value }))} placeholder="Toyota Hilux 4x4 DC" required />
              </FormField>
              <FormField label="Vehicle Type" required>
                <SearchableSelect options={VEHICLE_TYPE_OPTIONS} value={lvForm.vehicle_type} onChange={(v) => setLvForm((p) => ({ ...p, vehicle_type: v || 'DOUBLE_CABIN' }))} />
              </FormField>
              <FormField label="Site" required>
                <SearchableSelect options={siteOpts} value={lvForm.site_id} onChange={(v) => setLvForm((p) => ({ ...p, site_id: v }))} placeholder="Select Site" />
              </FormField>
              <FormField label="Seats" required>
                <NumberInput value={lvForm.seat_capacity} onChange={(s) => setLvForm((p) => ({ ...p, seat_capacity: s }))} min={1} suffix="Seats" />
              </FormField>
              <FormField label="Current Odometer (KM)">
                <NumberInput value={lvForm.current_odometer} onChange={(s) => setLvForm((p) => ({ ...p, current_odometer: s }))} allowDecimal suffix="KM" />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Vehicle
              </Button>
            </form>
          </Surface>

          <DataTable
            title={`Light Vehicle Fleet (${vehiclesQ.total})`}
            loading={vehiclesQ.loading}
            data={vehiclesQ.items}
            columns={[
              { key: 'unit_code', label: 'Unit / Plate', render: (_, r) => <div><div className="font-bold text-brand">{r.unit_code}</div><div className="text-[12px] text-ink-muted">{r.plate_number}</div></div> },
              { key: 'brand_model', label: 'Model & Type', render: (_, r) => <div><div className="font-bold text-ink">{r.brand_model}</div><div className="text-[12px] text-ink-muted">{VEHICLE_TYPE_LABELS[r.vehicle_type] || r.vehicle_type} • {r.seat_capacity} seats</div></div> },
              { key: 'current_odometer', label: 'Odometer', render: (v) => formatKm(v) },
              { key: 'fuel_level_pct', label: 'Fuel', render: (v) => `${v}%` },
              { key: 'status', label: 'Status', render: (v) => <Badge variant={getStatusBadgeVariant(v)}>{v}</Badge> },
              {
                key: 'actions',
                label: 'Action',
                render: (_, r) =>
                  r.status !== 'IN_USE' ? (
                    <Button
                      variant="white"
                      size="sm"
                      leftIcon={<Icon as={Wrench} size={13} />}
                      onClick={() => toggleVehicleMaint(r)}
                    >
                      {r.status === 'MAINTENANCE' ? 'Set Ready' : 'Set Maint.'}
                    </Button>
                  ) : (
                    <span className="text-[12px] text-ink-muted">On Trip</span>
                  ),
              },
            ]}
            footer={<Pagination page={vehiclesQ.page} totalPages={vehiclesQ.totalPages} total={vehiclesQ.total} pageSize={vehiclesQ.pageSize} onPageChange={vehiclesQ.setPage} />}
          />
        </>
      )}

      {/* 5. SITES */}
      {tab === 'sites' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4">
            <Heading as="h2" size="lg">Add Mining Site</Heading>
            <form
              onSubmit={(e) =>
                submitMaster(e, '/masters/sites', siteForm, () => {
                  setSiteForm({ code: '', name: '', region: '' });
                  sitesQ.refetch();
                }, 'Site')
              }
              className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end"
            >
              <FormField label="Site Code" required>
                <TextInput value={siteForm.code} onChange={(e) => setSiteForm((p) => ({ ...p, code: e.target.value }))} placeholder="SITE-BTM" required />
              </FormField>
              <FormField label="Site Name" required>
                <TextInput value={siteForm.name} onChange={(e) => setSiteForm((p) => ({ ...p, name: e.target.value }))} placeholder="Pit Bontang" required />
              </FormField>
              <FormField label="Region">
                <TextInput value={siteForm.region} onChange={(e) => setSiteForm((p) => ({ ...p, region: e.target.value }))} placeholder="East Kalimantan" />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Site
              </Button>
            </form>
          </Surface>
          <DataTable
            title={`Sites (${sitesQ.total})`}
            loading={sitesQ.loading}
            data={sitesQ.items}
            columns={[
              { key: 'code', label: 'Code', render: (v) => <span className="font-bold text-brand">{v}</span> },
              { key: 'name', label: 'Site Name' },
              { key: 'region', label: 'Region', render: (v) => v || '-' },
              { key: 'is_active', label: 'Status', render: (v) => <Badge variant={v ? 'blue' : 'muted'}>{v ? 'Active' : 'Inactive'}</Badge> },
            ]}
            footer={<Pagination page={sitesQ.page} totalPages={sitesQ.totalPages} total={sitesQ.total} pageSize={sitesQ.pageSize} onPageChange={sitesQ.setPage} />}
          />
        </>
      )}

      {/* 6. DEPARTMENTS */}
      {tab === 'departments' && (
        <>
          <Surface elevation="sm" className="p-5 flex flex-col gap-4">
            <Heading as="h2" size="lg">Add Department</Heading>
            <form
              onSubmit={(e) =>
                submitMaster(e, '/masters/departments', deptForm, () => {
                  setDeptForm({ code: '', name: '' });
                  deptsQ.refetch();
                }, 'Department')
              }
              className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end"
            >
              <FormField label="Code" required>
                <TextInput value={deptForm.code} onChange={(e) => setDeptForm((p) => ({ ...p, code: e.target.value }))} placeholder="LOG" required />
              </FormField>
              <FormField label="Department Name" required>
                <TextInput value={deptForm.name} onChange={(e) => setDeptForm((p) => ({ ...p, name: e.target.value }))} placeholder="Logistics & Supply" required />
              </FormField>
              <Button type="submit" variant="primary" disabled={saving} leftIcon={<Icon as={Plus} size="sm" />}>
                Save Department
              </Button>
            </form>
          </Surface>
          <DataTable
            title={`Departments (${deptsQ.total})`}
            loading={deptsQ.loading}
            data={deptsQ.items}
            columns={[
              { key: 'code', label: 'Code', render: (v) => <span className="font-bold text-brand">{v}</span> },
              { key: 'name', label: 'Department Name' },
              { key: 'is_active', label: 'Status', render: (v) => <Badge variant={v ? 'blue' : 'muted'}>{v ? 'Active' : 'Inactive'}</Badge> },
            ]}
            footer={<Pagination page={deptsQ.page} totalPages={deptsQ.totalPages} total={deptsQ.total} pageSize={deptsQ.pageSize} onPageChange={deptsQ.setPage} />}
          />
        </>
      )}
    </div>
  );
}
