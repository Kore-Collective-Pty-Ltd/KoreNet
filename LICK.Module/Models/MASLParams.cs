<<<<<<< HEAD
namespace LICK.Module.Models
{
    public sealed class MASLParams
    {
        public double Threshold { get; init; }
        public double Weight { get; init; }
        public string Policy { get; init; }
    }
}
||||||| merged common ancestors
=======
namespace LICK.Module.Models
{
    public class MASLParams
    {
        public double AlphaWeight { get; set; } = 1.0;
    }
}
>>>>>>> origin/main
