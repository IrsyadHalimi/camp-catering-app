export function todayISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function addDaysISO(baseDateStr, days = 1) {
  const d = baseDateStr ? new Date(`${baseDateStr}T00:00:00`) : new Date();
  d.setDate(d.getDate() + days);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function nowTimeISO() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export function formatTime(val) {
  if (!val) return '-';
  return String(val).slice(0, 5);
}

export function formatKm(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '-';
  return `${Number(val).toLocaleString('en-US', { maximumFractionDigits: 1 })} KM`;
}

export function getInitials(name = '') {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join('') || 'U';
}

export const ROOM_TYPE_OPTIONS = [
  { value: 'SINGLE', label: 'Single Room (1 Bed)' },
  { value: 'SHARED_2', label: 'Shared Room (2 Beds)' },
  { value: 'SHARED_4', label: 'Crew Dorm (4 Beds)' },
  { value: 'VIP', label: 'VIP / Executive Suite' },
];

export const ROOM_TYPE_LABELS = {
  SINGLE: 'Single (1 Bed)',
  SHARED_2: 'Shared (2 Beds)',
  SHARED_4: 'Crew (4 Beds)',
  VIP: 'VIP Suite',
};

export const MESS_PURPOSE_OPTIONS = [
  { value: 'ROSTER_ON', label: 'Roster On-Site Rotation' },
  { value: 'NEW_HIRE', label: 'New Employee Onboarding' },
  { value: 'SITE_VISIT', label: 'Management / Audit Visit' },
  { value: 'TRAINING', label: 'Training / Induction' },
];

export const MESS_PURPOSE_LABELS = {
  ROSTER_ON: 'Roster Rotation',
  NEW_HIRE: 'New Hire',
  SITE_VISIT: 'Site Visit',
  TRAINING: 'Training',
};

export const SHIFT_OPTIONS = [
  { value: 'SHIFT_1', label: 'Shift 1 (Day Shift)' },
  { value: 'SHIFT_2', label: 'Shift 2 (Night Shift)' },
];

export const MEAL_SLOT_OPTIONS = [
  { value: 'BREAKFAST', label: 'Breakfast (05:30 - 07:00)' },
  { value: 'LUNCH', label: 'Lunch (11:30 - 13:00)' },
  { value: 'DINNER', label: 'Dinner (18:00 - 19:30)' },
  { value: 'SUPPER', label: 'Night Supper (00:00 - 01:30)' },
];

export const MENU_TYPE_OPTIONS = [
  { value: 'REGULAR', label: 'Regular Meal Box' },
  { value: 'HALAL_SPECIAL', label: 'Halal Special Menu' },
  { value: 'EXTRA_PORTION', label: 'Extra Portion (Field Crew)' },
  { value: 'LOW_SUGAR', label: 'Low Sugar / Healthy Diet' },
  { value: 'VEGETARIAN', label: 'Vegetarian' },
];

export const MENU_TYPE_LABELS = {
  REGULAR: 'Regular',
  HALAL_SPECIAL: 'Halal Special',
  EXTRA_PORTION: 'Extra Portion',
  LOW_SUGAR: 'Low Sugar',
  VEGETARIAN: 'Vegetarian',
};

export const VEHICLE_TYPE_OPTIONS = [
  { value: 'DOUBLE_CABIN', label: '4x4 Double Cabin (Hilux / Triton)' },
  { value: 'SUV_4X4', label: '4x4 SUV (Fortuner / Pajero)' },
  { value: 'MINIBUS', label: 'Crew Minibus (Elf / HiAce)' },
  { value: 'MPV', label: 'Site MPV' },
];

export const VEHICLE_TYPE_LABELS = {
  DOUBLE_CABIN: '4x4 Double Cabin',
  SUV_4X4: '4x4 SUV',
  MINIBUS: 'Crew Minibus',
  MPV: 'Site MPV',
};

export const RETURN_CONDITION_OPTIONS = [
  { value: 'GOOD', label: 'Good — Ready for Next Trip' },
  { value: 'NEEDS_CLEANING', label: 'Needs Washing / Cleaning' },
  { value: 'MINOR_DAMAGE', label: 'Minor Scratch / Note to GA' },
  { value: 'MAINTENANCE_REQUIRED', label: 'Requires Workshop Maintenance' },
];

export function getStatusBadgeVariant(status) {
  const s = String(status || '').toUpperCase();
  if (['APPROVED', 'CHECKED_IN', 'CONFIRMED', 'DELIVERED', 'AVAILABLE', 'RETURNED', 'GOOD'].includes(s)) {
    return 'blue';
  }
  if (['PENDING', 'BOOKED', 'DISPATCHED', 'IN_USE', 'SHIFT_1', 'SHIFT_2'].includes(s)) {
    return 'sky';
  }
  if (['REJECTED', 'MAINTENANCE', 'MAINTENANCE_REQUIRED', 'MINOR_DAMAGE'].includes(s)) {
    return 'danger';
  }
  return 'muted';
}
