-- Run this SQL in your Supabase SQL Editor to create the `itineraries` table.

create extension if not exists "pgcrypto";

create table if not exists public.itineraries (
    id uuid primary key default gen_random_uuid(),
    created_at timestamptz not null default now(),
    destination text not null,
    days integer not null check (days > 0),
    budget numeric(12, 2) not null check (budget > 0),
    travel_style text not null,
    interests jsonb not null default '[]'::jsonb,
    budget_split jsonb not null,
    day_wise_plan jsonb not null,
    itinerary jsonb not null
);

create index if not exists itineraries_created_at_idx
    on public.itineraries (created_at desc);

-- Optional: Enable Row Level Security and allow public read/insert when using anon key
-- alter table public.itineraries enable row level security;
-- create policy "Allow public read" on public.itineraries for select using (true);
-- create policy "Allow public insert" on public.itineraries for insert with check (true);
