import numpy as np
import torch
from torch import nn
from copy import deepcopy


class Sequence(nn.Module):
    def __init__(self, kind, n):
        super().__init__()
        self.tcn = kind == "TCN"
        if self.tcn:
            self.net = nn.Sequential(
                nn.Conv1d(2, 12, 2, padding=1),
                nn.ReLU(),
                nn.Conv1d(12, 12, 2, dilation=2, padding=2),
                nn.ReLU(),
            )
        else:
            self.net = getattr(nn, kind)(2, 12, batch_first=True)
        self.head = nn.Sequential(nn.Linear(12 + n, 12), nn.ReLU(), nn.Linear(12, 1))

    def forward(self, x, w):
        state = (
            self.net(x.transpose(1, 2))[:, :, x.size(1) - 1]
            if self.tcn
            else self.net(x)[0][:, -1]
        )
        return self.head(torch.cat([state, w], 1)).ravel()


def train(kind, length, tr, va, cols, seed, path):
    assert torch.cuda.is_available()
    torch.manual_seed(seed)
    torch.cuda.reset_peak_memory_stats()
    cut = tr.date.sort_values().iloc[int(len(tr) * 0.82)]
    fit = tr[(tr.date < cut) & (tr.available <= cut)]
    stop = tr[tr.date >= cut]
    w = [c for c in cols if not c.startswith("pm_")]
    mu = fit[w].mean().fillna(0)
    sd = fit[w].std().replace(0, 1).fillna(1)

    def batch(df):
        x = df[[f"pm_d{i}" for i in range(4 + length, 4, -1)]].to_numpy()
        seq = np.stack([np.nan_to_num(np.log1p(x) / 6), np.isnan(x)], -1)
        return [
            torch.as_tensor(a, dtype=torch.float32, device="cuda")
            for a in [
                seq,
                ((df[w] - mu) / sd).fillna(0).to_numpy(),
                df.y.to_numpy() / 150,
            ]
        ]

    x, a, y = batch(fit)
    v, b, t = batch(stop)
    net = Sequence(kind, len(w)).cuda()
    opt = torch.optim.AdamW(net.parameters(), lr=0.005)
    loss = nn.SmoothL1Loss(beta=0.25)
    best = np.inf
    batch_size = (
        64 if torch.cuda.get_device_properties(0).total_memory >= 4 * 1024**3 else 16
    )
    for epoch in range(60):
        net.train()
        for ix in torch.randperm(len(y), device="cuda").split(batch_size):
            opt.zero_grad()
            err = loss(net(x[ix], a[ix]), y[ix])
            err.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        net.eval()
        with torch.no_grad():
            err = loss(net(v, b), t).item()
        if err < best - 1e-5:
            best = err
            state = deepcopy(net.state_dict())
            at = epoch
        elif epoch - at >= 8:
            break
    net.load_state_dict(state)
    torch.save(
        dict(
            state=state,
            columns=w,
            mu=mu.to_dict(),
            sd=sd.to_dict(),
            kind=kind,
            length=length,
            epoch=at + 1,
        ),
        path,
    )
    with torch.no_grad():
        p = net(*batch(va)[:2]).cpu().numpy() * 150
    return p, dict(
        epoch=at + 1, peak_bytes=torch.cuda.max_memory_allocated(), batch=batch_size
    )
