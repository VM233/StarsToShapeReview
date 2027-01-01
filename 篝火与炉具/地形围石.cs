using System;
using WorldUnset.Voxels;

// 本机待接入。X、Z 相对放置底心所在的格点，Y=0 是支撑面之上的第一层。
// 只给出要添的地形格。空白不能用于清除地图已有内容。
internal static class CampfireStoneRing
{
    public const int Width = 12, Height = 3;
    // 从 -Z 看向 +Z。每列从底向上连续，石肩和缝隙都占整数格。
    static readonly string[] Columns =
    {
        "....22.2....",
        "..12221221..",
        ".221...1.22.",
        ".22......22.",
        "211......112",
        "22........22",
        "22........22",
        ".12......211",
        ".32......32.",
        ".3321..1232.",
        "..11221211..",
        "....22.2....",
    };

    public static void Visit(int turns, Action<int, int, int, VoxelCell> emit)
    {
        if ((uint)turns > 3) throw new ArgumentOutOfRangeException(nameof(turns));
        if (VoxelGrid.CellsPerMeter != 10 || Columns.Length != Width)
            throw new InvalidOperationException("Check the map lattice.");
        var cell = VoxelCell.Fresh(VoxelMaterial.Stone);
        for (int row = 0; row < Columns.Length; ++row)
        {
            if (Columns[row].Length != Width) throw new InvalidOperationException("Invalid stone row.");
            for (int col = 0; col < Width; ++col)
            {
                char mark = Columns[row][col];
                if (mark == '.') continue;
                int height = mark - '0';
                if (height < 1 || height > Height) throw new InvalidOperationException("Invalid stone column.");
                int x = col - Width / 2, z = row - Width / 2;
                // 格子是 [x, x+1) 区间，绕底心向右转时，负轴的下角要再减一。
                for (int i = 0; i < turns; ++i) (x, z) = (z, -x - 1);
                for (int y = 0; y < height; ++y) emit(x, y, z, cell);
            }
        }
    }
}
