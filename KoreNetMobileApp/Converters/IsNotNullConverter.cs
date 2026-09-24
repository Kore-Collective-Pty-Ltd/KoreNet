using System.Globalization;

namespace KoreNetMobileApp.Converters;

public class IsNotNullConverter : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        return value != null;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        // One-way converter - ConvertBack not meaningful for null checks
        return Binding.DoNothing;
    }
}
