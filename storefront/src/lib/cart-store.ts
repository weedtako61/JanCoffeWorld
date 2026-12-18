'use client';

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { CartSnapshot, CatalogProduct } from '@/lib/types';

export interface CartItem {
  productId: number;
  quantity: number;
  product: Pick<CatalogProduct, 'id' | 'sku' | 'name' | 'slug' | 'price_kop' | 'base_unit' | 'units_per_pack' | 'main_image' | 'availability' | 'lead_time_text'>;
}

interface CartState {
  items: CartItem[];
  snapshot: CartSnapshot | null;
  hydrated: boolean;
  addItem: (product: CatalogProduct, quantity?: number) => void;
  setQuantity: (id: number, quantity: number) => void;
  removeItem: (id: number) => void;
  clear: () => void;
  setSnapshot: (value: CartSnapshot | null) => void;
  setHydrated: (value: boolean) => void;
}

export const useCartStore = create<CartState>()(persist((set, get) => ({
  items: [],
  snapshot: null,
  hydrated: false,
  addItem: (product, quantity = 1) => {
    const compact = {
      id: product.id, sku: product.sku, name: product.name, slug: product.slug,
      price_kop: product.price_kop, base_unit: product.base_unit,
      units_per_pack: product.units_per_pack, main_image: product.main_image,
      availability: product.availability, lead_time_text: product.lead_time_text
    };
    const old = get().items.find(item => item.productId === product.id);
    set(state => ({
      items: old
        ? state.items.map(item => item.productId === product.id ? { ...item, quantity: item.quantity + quantity, product: compact } : item)
        : [...state.items, { productId: product.id, quantity, product: compact }]
    }));
  },
  setQuantity: (id, quantity) => set(state => ({
    items: quantity > 0 && Number.isFinite(quantity)
      ? state.items.map(item => item.productId === id ? { ...item, quantity: Math.min(9999, quantity) } : item)
      : state.items.filter(item => item.productId !== id)
  })),
  removeItem: id => set(state => ({ items: state.items.filter(item => item.productId !== id) })),
  clear: () => set({ items: [], snapshot: null }),
  setSnapshot: snapshot => set({ snapshot }),
  setHydrated: hydrated => set({ hydrated })
}), {
  name: 'jcw-cart-v1',
  storage: createJSONStorage(() => localStorage),
  skipHydration: true,
  partialize: state => ({ items: state.items }) as CartState,
  onRehydrateStorage: () => state => state?.setHydrated(true)
}));
