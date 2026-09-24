using System.Globalization;

namespace SentinelMobileApp.Converters;

public class TabColorConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        if (value?.ToString() == parameter?.ToString())
            return Colors.Blue;
        return Colors.Gray;
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        // One-way converter - ConvertBack not used in tab color bindings
        return Binding.DoNothing;
    }
}

public class TabVisibilityConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        return value?.ToString() == parameter?.ToString();
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        // One-way converter - ConvertBack not used in visibility bindings
        return Binding.DoNothing;
    }
}

public class BoolToStatusConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        if (value is bool boolValue)
            return boolValue ? "Active" : "Inactive";
        return "Unknown";
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        // One-way converter - ConvertBack returns inverse of bool status
        if (value is string statusValue)
            return statusValue == "Active";
        return false;
    }
}

public class StringArrayConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        if (value is string[] array)
            return string.Join(", ", array);
        return string.Empty; // Production: empty string return
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        // Convert comma-separated string back to array
        if (value is string stringValue && !string.IsNullOrEmpty(stringValue))
            return stringValue.Split(new[] { ", " }, StringSplitOptions.RemoveEmptyEntries);
        return Array.Empty<string>(); // Production: empty array return
    }
}

public class BoolToColorConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        if (value is bool hasError)
            return hasError ? Colors.Red : Colors.Green;
        return Colors.Gray;
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        return Binding.DoNothing;
    }
}
