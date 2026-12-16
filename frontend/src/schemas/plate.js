import { z } from "zod";

export const MAX_IMAGE_MB = 8;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/bmp"];

export const firstError = (result) => result.error.issues[0]?.message;

// --- Upload ---------------------------------------------------------------

export const imageFileSchema = z
  .instanceof(File)
  .refine(
    (f) => ALLOWED_TYPES.includes(f.type),
    "Improper file format. Only JPG, JPEG, PNG and BMP images are allowed."
  )
  .refine((f) => f.size <= MAX_IMAGE_MB * 1024 * 1024, `Image must be under ${MAX_IMAGE_MB} MB`);

// --- Editing the plate text ------------------------------------------------

// Validates what the user types, and normalizes it (single spaces, uppercase)
export const plateNumberSchema = z
  .string()
  .trim()
  .min(1, "Enter the plate number")
  .max(20, "At most 20 characters")
  .regex(/^[A-Za-z0-9 -]+$/, "Use only letters, numbers, spaces and dashes")
  .transform((s) => s.replace(/\s+/g, " ").toUpperCase());

// --- API responses (scanSchema must come before scanListSchema) ------------

export const scanSchema = z.object({
  id: z.number(),
  image: z.string(),
  raw_text: z.string(),
  plate_number: z.string(),
  is_corrected: z.boolean(),
  created_at: z.string(),
});

export const scanListSchema = z.object({
  count: z.number(),
  page: z.number(),
  page_size: z.number(),
  total_pages: z.number(),
  next: z.boolean(),
  previous: z.boolean(),
  data: z.array(scanSchema),
});

// --- Data page filters --------------------------------------------------

export const ORDERINGS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  
];

export const filtersSchema = z
  .object({
    search: z.string().trim().max(20, "Search is at most 20 characters"),
    corrected: z.enum(["", "true", "false"]),
    dateFrom: z.string(),
    dateTo: z.string(),
    ordering: z.enum(["newest", "oldest"]),
  })
  .refine((f) => !f.dateFrom || !f.dateTo || f.dateFrom <= f.dateTo, {
    message: "'From' date must not be after 'To' date",
    path: ["dateTo"],
  });