create table if not exists public.festival_plans (
 user_id uuid primary key references auth.users(id) on delete cascade,
 data jsonb not null
);
alter table public.festival_plans enable row level security;
create policy "Users manage own plans" on public.festival_plans for all to authenticated using (auth.uid()=user_id) with check (auth.uid()=user_id);
