"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { format } from "date-fns";
import { es } from "date-fns/locale";
import { Calendar, Users, Clock, CheckCircle2, XCircle } from "lucide-react";

export default function ReservationsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["reservations"],
    queryFn: async () => {
      const res = await api.get("/reservations");
      return res.data;
    }
  });

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-bold text-white">Gestión de Reservas</h2>
      </div>

      <div className="bg-zinc-900 border border-zinc-800 rounded-lg overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead className="bg-zinc-950 text-zinc-400 font-medium">
            <tr>
              <th className="px-6 py-4">Cliente</th>
              <th className="px-6 py-4">Fecha y Hora</th>
              <th className="px-6 py-4">Personas</th>
              <th className="px-6 py-4">Estado</th>
              <th className="px-6 py-4">Mesa</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {isLoading && (
              <tr>
                <td colSpan={5} className="px-6 py-8 text-center text-zinc-500">
                  Cargando reservas...
                </td>
              </tr>
            )}
            
            {data?.items?.map((res: any) => (
              <tr key={res.id} className="hover:bg-zinc-800/50 transition-colors">
                <td className="px-6 py-4">
                  <div className="font-medium text-white">{res.customer_name}</div>
                  <div className="text-zinc-500 text-xs">{res.customer_contact}</div>
                </td>
                <td className="px-6 py-4 text-zinc-300">
                    <div className="flex items-center gap-2">
                        <Calendar className="h-3 w-3 text-zinc-500" />
                        {format(new Date(res.reservation_time), "PPP", { locale: es })}
                    </div>
                </td>
                <td className="px-6 py-4 text-zinc-300">
                    <div className="flex items-center gap-2">
                        <Users className="h-3 w-3 text-zinc-500" />
                         {res.guest_count}
                    </div>
                </td>
                <td className="px-6 py-4">
                   <StatusBadge status={res.status} />
                </td>
                <td className="px-6 py-4 text-zinc-300">
                    {res.table ? (
                        <span className="font-mono bg-zinc-950 border border-zinc-800 px-2 py-1 rounded text-xs">
                            Mesa {res.table.table_number}
                        </span>
                    ) : (
                        <span className="text-zinc-600 italic">--</span>
                    )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
    if (status === 'CONFIRMED') return <span className="text-green-500 bg-green-500/10 px-2 py-1 rounded text-xs">Confirmada</span>;
    if (status === 'CANCELLED') return <span className="text-red-500 bg-red-500/10 px-2 py-1 rounded text-xs">Cancelada</span>;
    return <span className="text-zinc-500 bg-zinc-800 px-2 py-1 rounded text-xs">{status}</span>;
}
